"""Placeholder for the runconf-ui backend used by the configuration editor.

``MockRunconfService`` stands in for the runconf-ui gRPC server, mocking only
the RPCs the pages use so far. Messages are plain dicts keyed by the proto field
names, following ``RunconfService`` in runconfschema's improved_api branch:
https://github.com/DUNE-DAQ/runconfschema/tree/hwallace/feature/improved_api/schema/runconfschema

The schema is still a prototype, so replace this module with a real client once
it settles.
"""

from typing import Literal, NotRequired, TypedDict


class Response(TypedDict):
    """``Response``: the outcome of a request."""

    outcome: Literal["SUCCESS", "FAIL", "UNKNOWN"]
    message: NotRequired[str]


class DropDownContent(TypedDict):
    """``DropDownContent``: the values listed in one dropdown."""

    values: list[str]


class Initialisation(TypedDict):
    """``Initialisation``: the dropdowns and versions a frontend starts from."""

    daq_version: str
    apparatus: str
    structure: dict[str, str]
    dropdowns: dict[str, DropDownContent]


class DropDownSelection(TypedDict):
    """``DropDownSelection``: a value picked in a dropdown."""

    key: str
    value: str


class DropDownUpdate(TypedDict):
    """``DropDownUpdate``: new dropdown contents, and the dropdowns to clear."""

    response: Response
    update: dict[str, DropDownContent]
    resets: list[str]


class ConfigTreeNode(TypedDict):
    """``ConfigTreeNode``: an object (``uid@Class``, with a state) or a relationship."""

    label: str
    state: NotRequired[Literal["INCLUDED", "EXCLUDED", "PARENT_EXCLUDED"]]
    children: list["ConfigTreeNode"]


class ConfigurationInfo(TypedDict):
    """``ConfigurationInfo``: a summary of the loaded configuration."""

    response: Response
    config_open: bool
    apparatus: str
    daq_version: NotRequired[str]
    config_file: NotRequired[str]
    current_file: NotRequired[str]
    session_name: NotRequired[str]
    config_tree: list[ConfigTreeNode]


class ConfigurationOutcome(TypedDict):
    """``ConfigurationOutcome``, without the node ``groups``, which aren't mocked yet."""

    response: Response


class RunconfCommandRequest(TypedDict):
    """``RunconfCommandRequest``."""

    command: Literal["QUIT", "CREATE_QUIT", "RESET", "HELP"]


StringValue = TypedDict("StringValue", {"@type": str, "value": str})
"""A ``google.protobuf.StringValue`` packed in an ``Any``."""


class RunconfCommandResponse(TypedDict):
    """``RunconfCommandResponse``. ``CREATE_QUIT`` details hold the created file's path."""

    response: Response
    command: Literal["QUIT", "CREATE_QUIT", "RESET", "HELP"]
    details: NotRequired[StringValue]


class MockCatalogue(TypedDict):
    """What the mocked server lists: an apparatus, its versions and their sessions."""

    apparatus: str
    default_version: str
    sessions: dict[str, list[str]]


MOCK_CATALOGUE: MockCatalogue = {
    "apparatus": "np02",
    "default_version": "fddaq-v5.3.0",
    "sessions": {
        "fddaq-v5.3.0": [
            "hd-coldbox-session",
            "np02-emu-session",
            "np02-session",
            "np02-tde-session",
            "np04-emu-session",
            "np04-session",
        ]
    },
}


def _mock_config_tree(session_name: str) -> list[ConfigTreeNode]:
    """Return the entries below a mocked production Session, with everything included."""
    apparatus = session_name.removesuffix("-session")
    relations = [
        ("environment", f"{apparatus}-common-env@VariableSet"),
        ("segment", f"{apparatus}-root-segment@Segment"),
        ("infrastructure_applications", "local-connection-server@ConnectivityService"),
        ("detector_configuration", f"{apparatus}-detector-config@DetectorConfig"),
        ("opmon_uri", f"{apparatus}-opmon-uri@OpMonURI"),
    ]
    return [
        {"label": relation, "children": [{"label": obj, "state": "INCLUDED", "children": []}]}
        for relation, obj in relations
    ]


class MockRunconfService:
    """An in-memory stand-in for a booted runconf-ui server.

    Like the real server, it holds the selected version and session and the
    opened configuration.
    """

    def __init__(self, catalogue: MockCatalogue = MOCK_CATALOGUE) -> None:
        """Serve ``catalogue``, with nothing selected yet."""
        self._catalogue = catalogue
        self._version = ""
        self._session = ""
        self._open_session = ""

    def _dropdowns(self) -> dict[str, DropDownContent]:
        return {
            "version": {"values": list(self._catalogue["sessions"])},
            "session": {"values": list(self._catalogue["sessions"].get(self._version, []))},
        }

    def initialise(self) -> Initialisation:
        """``initialise``: the dropdowns and versions as they currently are."""
        return {
            "daq_version": self._version,
            "apparatus": self._catalogue["apparatus"],
            "structure": {"version": self._catalogue["default_version"]},
            "dropdowns": self._dropdowns(),
        }

    def select_dropdown(self, request: DropDownSelection) -> DropDownUpdate:
        """``select_dropdown``: pick a ``version`` or a ``session``, or clear it with ``""``."""
        key, value = request["key"], request["value"]
        resets: list[str] = []
        if key not in self._dropdowns() or (
            value and value not in self._dropdowns()[key]["values"]
        ):
            response: Response = {"outcome": "FAIL", "message": f"{value!r} is not a {key}"}
        elif key == "version":
            self._version, self._session, resets = value, "", ["session"]
            response = {"outcome": "SUCCESS", "message": f"Set {key} to {value}"}
        else:
            self._session = value
            response = {"outcome": "SUCCESS", "message": f"Set {key} to {value}"}
        return {"response": response, "update": self._dropdowns(), "resets": resets}

    def open_configuration(self, request: dict[str, dict[str, str]]) -> ConfigurationOutcome:
        """``open_configuration``: load the selected session (the server ignores ``request``)."""
        if not self._session:
            return {"response": {"outcome": "FAIL", "message": "No session selected."}}
        self._open_session = self._session
        return {"response": {"outcome": "SUCCESS", "message": "Opened configuration"}}

    def get_configuration_info(self) -> ConfigurationInfo:
        """``get_configuration_info``: the open configuration's files and tree."""
        info: ConfigurationInfo = {
            "response": {"outcome": "SUCCESS"},
            "config_open": bool(self._open_session),
            "apparatus": self._catalogue["apparatus"],
            "config_tree": [],
        }
        if session := self._open_session:
            info["daq_version"] = self._version
            info["config_file"] = f"/mock/prod-configs/{session}.data.xml"
            info["current_file"] = f"/mock/working-copies/{session}.data.xml"
            info["session_name"] = session
            info["config_tree"] = _mock_config_tree(session)
        return info

    def runconf_command(self, request: RunconfCommandRequest) -> RunconfCommandResponse:
        """``runconf_command``: only ``CREATE_QUIT`` is mocked."""
        command = request["command"]
        if command != "CREATE_QUIT" or not self._open_session:
            return {
                "response": {"outcome": "FAIL", "message": f"{command} failed."},
                "command": command,
            }
        apparatus = self._open_session.removesuffix("-session")
        path = f"/mock/run-configs/{apparatus}_20260101T000000.data.xml"
        return {
            "response": {"outcome": "SUCCESS", "message": "Configuration saved"},
            "command": command,
            "details": {"@type": "type.googleapis.com/google.protobuf.StringValue", "value": path},
        }


def get_runconf_service() -> MockRunconfService:
    """Return a fresh mock server; the pages replay the selection on it each request."""
    return MockRunconfService()

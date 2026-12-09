# EQMBot implementation record

The user approved starting EQMBot after the scoped API on December 9, 2026. The first implementation is included in 2.6.1. See the [operator/command guide](../eqmbot.md) and [API contract](../integrations-v1.md).

Signed HTTP interactions and a dedicated optional RQ worker handle sixteen registered slash subcommands. Settings controls encrypted credentials, public-key rotation, per-server role/channel command policies, public reply consent and public corporation/market watches. Profile pairing grants selected owner-bound scopes through a single-use ten-minute code. Permission/identity changes are rechecked before disclosure; arbitrary endpoint forwarding is excluded.

Pending activation: real Discord application credentials, installation into intended servers, role/channel selection, optional worker startup and configuration/verification of the deployed bot. Automated tests and captures use synthetic identities and mocked transports; no live bot messages/watches were started. Future endpoints require deliberate scope/projection/handler registration and tests. Quiet hours, private watches, richer pagination and conversational AI are later work.

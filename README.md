# COSC330 Cloud Operations Demonstrations

The project contains an interactive C math/trigonometry menu backed by a
systemd service, an EC2-to-EC2 file transfer, and an EC2-to-S3 workflow. The
Python services load their settings from Lua and write operation events to
Neo4j.

## Project layout

- `part1-shellhomework/` - C shell and Lua examples
- `part2-systemd/` - persistent menu backend and systemd unit
- `part3-sockets/` - Python TCP file-transfer client and server
- `part4-s3/` - Python S3 create/upload/list/download workflow
- `shared/` - Lua configuration loader and Neo4j event recorder
- `tests/` - offline tests for config, transfer, menu calculations, and S3 workflow

## Dependencies and local tests


```sh
sudo apt install python3 python3-venv
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The tests use a local socket pair and a fake S3 client. They do not require AWS
credentials or a running Neo4j database.

Build and run the original C shell:

```sh
make -C part1-shellhomework
./part1-shellhomework/shell
```

The interactive C menu connects to the systemd backend at
`/run/cosc330-menu/menu.sock`; start the service first as described below. The
standalone Lua example can be run with `lua part1-shellhomework/main.lua` after
installing a Lua interpreter.

## Neo4j monitoring configuration

All three demonstrations require a reachable Neo4j database and create
`:OperationEvent` nodes. Set these variables in the process environment:

```sh
NEO4J_URI=bolt://NEO4J_PRIVATE_IP:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=replace-with-your-secret (seventyfour)
NEO4J_DATABASE=neo4j
```

Use the database's actual URI, username, and password. Do not commit credentials
or put them in the Lua configuration files. On EC2, permit Bolt traffic only
from the application instances (or use a secured managed Neo4j endpoint).

Inspect recent activity in Neo4j Browser:

```cypher
MATCH (event:OperationEvent)
RETURN event.event_type, event.occurred_at, event.details_json
ORDER BY event.occurred_at DESC
LIMIT 20;
```

`shared/integration.py` executes the trusted Lua configuration files with Lupa
and writes event type, timestamp, and JSON-encoded details to Neo4j. It fails
explicitly when required credentials or connectivity are unavailable.

## Part 2 — persistent systemd service

The C menu remains interactive in the terminal. Each menu choice sends its
calculation to `part2-systemd/service_app.py` over a local Unix socket. The
systemd service runs this backend continuously, logs requests to the journal,
and records calculations in Neo4j; it does not try to display a menu without a
terminal.

For a local Linux VM or EC2 instance, install the code and dependencies:

```sh
sudo apt install build-essential
sudo install -d /opt/cosc330-project /etc/cosc330-project
sudo cp -R shared part1-shellhomework part2-systemd requirements.txt /opt/cosc330-project/
sudo make -C /opt/cosc330-project/part1-shellhomework
sudo python3 -m venv /opt/cosc330-project/.venv
sudo /opt/cosc330-project/.venv/bin/pip install -r /opt/cosc330-project/requirements.txt
sudoedit /etc/cosc330-project/neo4j.env
```

Put the Neo4j variables shown above in `neo4j.env` (without `export`), then
restrict the file and install the unit:

```sh
sudo chmod 600 /etc/cosc330-project/neo4j.env
sudo install -m 644 part2-systemd/myshell.service /etc/systemd/system/myshell.service
sudo systemctl daemon-reload
sudo systemctl enable --now myshell.service
```

Once the service is active, run the interactive menu from the installed copy:

```sh
/opt/cosc330-project/part1-shellhomework/shell
```

Or, from the repository after building, use `./part1-shellhomework/shell`.
When the service is active, it handles calculations and records them. If its
socket is missing or the service is stopped, the menu warns once and performs
calculations locally; those fallback results are not recorded in Neo4j.

Manage the service and view its journal:

```sh
sudo systemctl status myshell.service
sudo journalctl -u myshell.service -f
sudo systemctl stop myshell.service
sudo systemctl start myshell.service
sudo systemctl disable myshell.service
```

`start` and `stop` affect the current process; `enable` and `disable` control
startup at boot. The unit's `[Unit]` section describes the service, `[Service]`
sets the command, runtime identity, restart policy, and filesystem protections,
and `[Install]` attaches it to `multi-user.target` for boot startup.

## Part 3 — EC2-to-EC2 file transfer

The Python client and server use a length-prefixed TCP stream, enforce the
configured maximum file size, and save received data to a temporary file before
atomically replacing the destination. Both sides record success or failure
events in Neo4j. Lua settings are in `part3-sockets/transfer_config.lua`.
The original `server.c` and `client.c` files are loopback-only examples; use the
Python pair below for the EC2 transfer and monitoring requirements.

On both EC2 instances, install Python dependencies and copy the `shared/` and
`part3-sockets/` directories. Configure the Neo4j environment variables on both
instances. In the VPC security group, allow TCP port 5000 from the same
application security group; do not expose this unauthenticated, unencrypted
transfer port to the public internet.

On the server instance:

```sh
python3 part3-sockets/server.py
```

The server listens on `0.0.0.0:5000` and writes `received_file1.txt` beside its
scripts. On the client instance, create the input file and set the server's
private IP:

```sh
printf 'COSC330 transfer test\n' > part3-sockets/file1.txt
TRANSFER_SERVER_HOST=10.0.0.10 python3 part3-sockets/client.py
```

Replace `10.0.0.10` with the server's private IP. Compare the source and
received file (for example, with `sha256sum`) on their respective instances.
`TRANSFER_PORT` can override the default port 5000.

## Part 4 — EC2-to-S3 operations

`part4-s3/s3_app.py` creates `output.txt` with a UTC timestamp and system
information, uploads it, lists all bucket objects, and downloads that object as
`downloaded_output.txt`. Each operation is recorded in Neo4j. Bucket, region,
key, and filenames are configured in `part4-s3/s3_config.lua`.

Attach an EC2 instance role that permits `s3:PutObject` and `s3:GetObject` on the
target bucket's objects and `s3:ListBucket` on the bucket. The AWS SDK uses the
instance role; do not add static AWS credentials to the repository. Set the
bucket and region in the environment and run:

```sh
export S3_BUCKET=your-existing-bucket
export AWS_REGION=us-east-1
python3 part4-s3/s3_app.py
cmp part4-s3/output.txt part4-s3/downloaded_output.txt
```

The Neo4j variables must also be set for this process.

## Demonstration status

The automated tests validate local file transfer, Lua configuration, calculator
behavior, and the S3 workflow with a fake S3 client. They do not prove operation
on EC2, access to a real S3 bucket, or connectivity to a live Neo4j database.
Run the Part 2–4 procedures in your VM/AWS environment to capture that
environment-specific demonstration evidence.

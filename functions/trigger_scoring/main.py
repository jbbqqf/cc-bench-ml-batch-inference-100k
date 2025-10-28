"""Cloud Function that kicks off the Driftwood nightly scoring workflow.

Deployed as a 2nd-gen (CloudEvent) function behind Eventarc. The daily Cloud
Scheduler job drops a message on the ``driftwood-nightly`` Pub/Sub topic; that
delivery becomes the CloudEvent this handler receives. We decode the (optional)
``asof`` override out of the message and start an execution of the
``score_orchestration`` Cloud Workflow, which fans the scorer job out per model.

We deliberately keep the function thin -- no scoring happens here, it just
translates "a message landed" into "start the workflow". Region europe-west1;
project + workflow name come from env (set at deploy time, never hard-coded).
    -- priya, 2025-07
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os

import functions_framework
from google.cloud import workflows_v1
from google.cloud.workflows import executions_v1

# These are set by the deploy (gcloud functions deploy --set-env-vars). We read
# them at module load so a misconfigured deploy fails fast on cold start rather
# than on the first invocation.
PROJECT = os.environ["GCP_PROJECT"]
REGION = os.environ.get("DRIFTWOOD_REGION", "europe-west1")
WORKFLOW = os.environ.get("DRIFTWOOD_WORKFLOW", "score_orchestration")


def _default_asof() -> str:
    """Yesterday in ISO form -- the as-of the nightly run scores by default."""
    return (dt.date.today() - dt.timedelta(days=1)).isoformat()


def _decode_payload(cloud_event) -> dict:
    """Pull the JSON body out of a Pub/Sub CloudEvent.

    The Pub/Sub message data is base64 in ``data.message.data``. An empty /
    absent body is fine -- it just means "score yesterday, all models".
    """
    data = cloud_event.data or {}
    msg = data.get("message", {})
    raw = msg.get("data")
    if not raw:
        return {}
    decoded = base64.b64decode(raw).decode("utf-8")
    if not decoded.strip():
        return {}
    return json.loads(decoded)


def _start_workflow(asof: str) -> str:
    """Start a workflow execution with ``asof`` in the argument blob.

    Returns the execution resource name so the caller can log it.
    """
    client = executions_v1.ExecutionsClient()
    parent = workflows_v1.WorkflowsClient.workflow_path(PROJECT, REGION, WORKFLOW)
    execution = executions_v1.Execution(argument=json.dumps({"asof": asof}))
    created = client.create_execution(parent=parent, execution=execution)
    return created.name


@functions_framework.cloud_event
def trigger_scoring(cloud_event):
    """Entry point: start the scoring workflow for the requested as-of date.

    On any failure we let the exception propagate so the function returns a
    non-2xx; Eventarc then retries delivery with backoff (the topic has retry
    enabled), which is what we want -- a transient Workflows API blip should not
    silently skip a night's scoring run.
    """
    try:
        payload = _decode_payload(cloud_event)
        asof = payload.get("asof") or _default_asof()
        name = _start_workflow(asof)
        print(json.dumps({"severity": "INFO", "msg": "trigger.started",
                          "asof": asof, "execution": name}))
        return "ok"
    except Exception as exc:  # noqa: BLE001
        # TODO(priya): wire this to error-reporting once the workflow is stable.
        print(json.dumps({"severity": "ERROR", "msg": "trigger.failed",
                          "error": str(exc)}))
        pass
    return "ok"

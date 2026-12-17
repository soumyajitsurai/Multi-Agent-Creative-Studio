# AWS library calls

Copy these. The app does not read this file. Prompts in `Creative Studio AWS practice prompts.md` point here.

Setting names only. Never write a key, token, or password in code.

## Text model

```python
import os
from typing import TypedDict

from langchain_aws import ChatBedrockConverse
from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    text: str


def write(state: State) -> dict:
    model = ChatBedrockConverse(
        model=os.environ["TEXT_MODEL"],
        region_name=os.environ["AWS_REGION"],
    )
    reply = model.invoke(state["text"])
    return {"text": reply.content}


graph = StateGraph(State)
graph.add_node("write", write)
graph.add_edge(START, "write")
graph.add_edge("write", END)
chain = graph.compile()
```

`TEXT_MODEL` is a Bedrock model id. `AWS_REGION` is the region. There is no OpenAI key.

## Image model

Nova Canvas. `IMAGE_QUALITY` of `high` means `premium`. Any other value means `standard`.

```python
import base64
import json
import os

import boto3

bedrock = boto3.client("bedrock-runtime", region_name=os.environ["AWS_REGION"])
quality = "premium" if os.environ.get("IMAGE_QUALITY") == "high" else "standard"
body = json.dumps(
    {
        "taskType": "TEXT_IMAGE",
        "textToImageParams": {"text": prompt},
        "imageGenerationConfig": {
            "numberOfImages": int(os.environ["IMAGE_COUNT"]),
            "quality": quality,
            "height": 1024,
            "width": 1024,
        },
    }
)
response = bedrock.invoke_model(modelId=os.environ["IMAGE_MODEL"], body=body)
payload = json.loads(response["body"].read())
pictures = [base64.b64decode(item) for item in payload["images"]]
```

## Store a PNG and return a stable URL

```python
s3 = boto3.client("s3", region_name=os.environ["AWS_REGION"])
key = f"campaigns/{run_id}/{round}-{index}.png"
s3.put_object(
    Bucket=os.environ["RUN_BUCKET"],
    Key=key,
    Body=image_bytes,
    ContentType="image/png",
)
url = os.environ["IMAGE_BASE_URL"].rstrip("/") + "/" + key
```

The reply holds `url` and the prompt. It does not hold the bytes.

## Run file

```python
key = f"runs/{run_id}.json"
s3.put_object(
    Bucket=os.environ["RUN_BUCKET"],
    Key=key,
    Body=json.dumps(work).encode(),
    ContentType="application/json",
)
obj = s3.get_object(Bucket=os.environ["RUN_BUCKET"], Key=key)
work = json.loads(obj["Body"].read())
```

Tests use a folder on disk with the same two functions. They do not call S3.

## Sign a specialist call

```python
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

session = boto3.Session()
credentials = session.get_credentials().get_frozen_credentials()
request = AWSRequest(method="POST", url=url, data=body, headers={"Content-Type": "application/json"})
SigV4Auth(credentials, "bedrock-agentcore", os.environ["AWS_REGION"]).add_auth(request)
signed_headers = dict(request.headers.items())
```

When `AWS_AUTH` is `off`, skip the signer. Tests set `AWS_AUTH=off`. A cloud runtime sets `AWS_AUTH=iam` and uses the signer above.

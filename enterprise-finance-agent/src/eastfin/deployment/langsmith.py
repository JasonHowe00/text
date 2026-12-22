import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence
from langsmith import Client
from langsmith import schemas as ls_schemas
from eastfin.evaluation.datasets import build_revenue_eval_dataset
class DeploymentAuthError(ValueError):
    pass
class LangSmithDeployer:
    def __init__(self, org_id, endpoint=None, api_key=None, client=None):
        self._org_id = org_id
        self._endpoint = endpoint or os.environ.get("LANGSMITH_ENDPOINT") or "https://api.smith.langchain.com"
        self._api_key = api_key or os.environ.get("LANGSMITH_API_KEY") or os.environ.get("LANGCHAIN_API_KEY")
        self._client = client
    def _make_client(self):
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise DeploymentAuthError(
                "No LangSmith API key found. Set LANGSMITH_API_KEY or LANGCHAIN_API_KEY, "
                "or pass one to the deployer."
            )
        return Client(api_url=self._endpoint, api_key=self._api_key)
    def deploy(self, *, seed=20261221, data_dir=None, dataset_name="eastfin-revenue-pilot", keep_data=True, project_name=None, split=None, include_reasoning=True, include_hitl=True, metadata=None):
        owned_scratch = None
        if data_dir is None:
            owned_scratch = Path(tempfile.mkdtemp(prefix="eastfin-deploy-"))
            data_dir = owned_scratch
            keep_data = True
        try:
            dataset = build_revenue_eval_dataset(
                seed=seed,
                data_dir=data_dir,
                dataset_name=dataset_name,
                include_reasoning=include_reasoning,
                include_hitl=include_hitl,
                keep_data=keep_data,
            )
            client = self._make_client()
            created_dataset = client.create_dataset(
                dataset_name=dataset_name,
                description="Deterministic revenue verification examples for the EAST-FIN enterprise finance and risk agent.",
                data_type=ls_schemas.DataType.kv,
                metadata={
                    "seed": seed,
                    "run_id": dataset["run_id"],
                    "strategy": dataset["schema"][0] if dataset["schema"] else "plan_and_solve_react_reflection",
                    "org_id": self._org_id,
                    "source": "eastfin",
                    "deployed_from": "revenue-pilot",
                    **(metadata or {}),
                },
            )
            examples = [
                ls_schemas.ExampleCreate(
                    inputs=example["input"],
                    reference_outputs=example["expected"],
                    metadata=example["metadata"],
                    split=split,
                )
                for example in dataset["examples"]
            ]
            client.create_examples(
                dataset_name=dataset_name,
                examples=examples,
                dangerously_allow_filesystem=False,
                max_concurrency=3,
            )
            project_id = None
            created_project = None
            if project_name:
                created_project = client.create_project(project_name=project_name, reference_dataset_id=created_dataset.id)
                project_id = str(getattr(created_project, "id", ""))
            return {
                "status": "deployed",
                "org_id": self._org_id,
                "endpoint": self._endpoint,
                "dataset_name": dataset_name,
                "dataset_id": str(created_dataset.id),
                "example_count": len(examples),
                "split": split,
                "project_name": project_name,
                "project_id": project_id,
                "seed": seed,
                "run_id": dataset["run_id"],
                "metadata": {"seed": seed, "run_id": dataset["run_id"], "strategy": dataset["schema"][0] if dataset["schema"] else "plan_and_solve_react_reflection", "org_id": self._org_id, "source": "eastfin", "deployed_from": "revenue-pilot", **(metadata or {})},
            }
        finally:
            if owned_scratch is not None:
                shutil.rmtree(owned_scratch, ignore_errors=True)

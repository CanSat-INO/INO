"""Regression tests for GitHub write rejection and safe retry.

All API responses and remote writes are simulated.
No live GitHub repository is required.
"""

import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import unquote

import pytest

lab = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(lab))
sys.path.insert(0, str(lab / "tests"))

import github_sync
import project_auto_core as core
import records
import test_project_auto as fixtures


@pytest.mark.parametrize(
    "code,reason,delay",
    [
        (403, "permission", 300),
        (409, "conflict", 60),
        (422, "conflict", 60),
    ],
)
def test_api_write_rejection(code, reason, delay):
    api = core.ProjectAPI(
        repository="example/test",
        branch="main",
    )

    response = SimpleNamespace(
        returncode=1,
        stdout=(
            f"HTTP/2.0 {code} Error\r\n\r\n"
            '{"message":"Synthetic protected branch error"}'
        ),
        stderr="Synthetic error",
    )

    with patch.object(
        api, "_get_file", return_value=None
    ), patch.object(
        core.subprocess, "run", return_value=response
    ) as run:

        with pytest.raises(github_sync.SyncError) as caught:
            api._put_new_file(
                "synthetic.txt",
                b"TEST DATA",
                "Synthetic test",
            )

        assert run.call_count == 1

        payload = json.loads(
            run.call_args.kwargs["input"]
        )

        assert payload["branch"] == "main"

    error = caught.value

    assert error.http_status == code
    assert error.reason == reason
    assert error.retry_after >= delay

    assert "Synthetic protected branch error" not in str(error)


@pytest.mark.parametrize("code", [403, 409, 422])
def test_legacy_api_write_rejection(code):
    api = github_sync.GitHubSync(
        repository="example/test",
        branch="main",
    )

    response = SimpleNamespace(
        returncode=1,
        stdout="",
        stderr=f"HTTP {code}: synthetic refusal",
    )

    with patch.object(
        api, "_get_file", return_value=None
    ), patch.object(
        github_sync.subprocess, "run", return_value=response
    ) as run:

        with pytest.raises(github_sync.SyncError):
            api._put_new_file(
                "synthetic.txt",
                b"TEST DATA",
                "Synthetic test",
            )

        assert run.call_count == 1


def _local_paths(root):
    ledger = Path(records.RECORDS_FILE)
    attachments = Path(records.ATTACHMENTS_DIR)

    root = root.resolve()

    assert ledger.resolve().is_relative_to(root)
    assert attachments.resolve().is_relative_to(root)
    assert not ledger.is_symlink()
    assert not attachments.is_symlink()

    return ledger, attachments


def snapshot(root):
    ledger, attachments = _local_paths(root)

    files = {}

    for path in attachments.rglob("*"):
        assert not path.is_symlink()

        if path.is_file():
            files[str(path.relative_to(attachments))] = (
                path.read_bytes()
            )

    return ledger.read_bytes(), files


@pytest.mark.parametrize("code", [403, 409, 422])
def test_local_data_survives_rejection_and_retry(
    code, tmp_path, monkeypatch
):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    # 既存の共有試験用fixtureを再利用する
    method = (
        "test_offline_incomplete_upload_is_retryable_and_not_visible"
    )

    candidates = [
        cls
        for _, cls in inspect.getmembers(
            fixtures, inspect.isclass
        )
        if cls.__module__ == fixtures.__name__
        and issubclass(cls, unittest.TestCase)
        and hasattr(cls, method)
    ]

    assert len(candidates) == 1, candidates

    api_classes = [
        cls
        for _, cls in inspect.getmembers(
            fixtures, inspect.isclass
        )
        if cls.__module__ == fixtures.__name__
        and issubclass(cls, core.ProjectAPI)
        and "_api" in cls.__dict__
    ]

    assert len(api_classes) == 1, api_classes

    fake_api = api_classes[0]
    original_api = fake_api._api

    case = candidates[0](method)
    setup_done = False

    try:
        case.setUp()
        setup_done = True

        _local_paths(tmp_path)
        rec = case.record()

        manifest = (
            f'{case.remote}/records/{rec["id"]}.json'
        )

        before = snapshot(tmp_path)
        rejected = []

        def reject_manifest(
            self, method, endpoint,
            data=None, *, allow_404=False
        ):
            if (
                method == "PUT"
                and unquote(
                    endpoint.split("?", 1)[0]
                ).endswith("/" + manifest)
            ):
                rejected.append(endpoint)

                return core.ProjectAPI.parse_response(
                    f"HTTP/2.0 {code} Error\r\n\r\n{{}}",
                    1,
                )

            return original_api(
                self, method, endpoint,
                data, allow_404=allow_404,
            )

        with patch.object(
            fake_api, "_api", reject_manifest
        ):
            with pytest.raises(github_sync.SyncError) as caught:
                case.cycle()

        assert rejected
        assert caught.value.http_status == code

        # 失敗後も台帳と添付ファイルが完全に一致
        assert snapshot(tmp_path) == before

        # 未完成の実験記録を公開済みと扱わない
        assert manifest not in case.server.files

        # 模擬エラーを解除して再試行
        case.cycle()

        assert manifest in case.server.files

        assert any(
            item["id"] == rec["id"]
            for item in records.load_records()
        )

    finally:
        try:
            if setup_done:
                case.tearDown()
        finally:
            case.doCleanups()

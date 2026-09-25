"""Native Windows regression for the stdio MCP grandchild leak (#122378)."""

import subprocess
import sys
import time

import psutil
import pytest


@pytest.mark.windows_only
def test_gateway_job_reaps_nested_stdio_process_after_abrupt_exit(tmp_path):
    marker = tmp_path / "grandchild.pid"
    grandchild = (
        "import os, pathlib, sys, time; "
        "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(120)"
    )
    owner = f"""
import os
import pathlib
import subprocess
import sys
import time
from hermes_cli.process_identity import attach_self_to_kill_on_close_job

assert attach_self_to_kill_on_close_job(), 'job self-attach failed'
subprocess.Popen([sys.executable, '-c', {grandchild!r}, sys.argv[1]],
                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL)
deadline = time.monotonic() + 15
while not pathlib.Path(sys.argv[1]).exists():
    assert time.monotonic() < deadline, 'nested process never started'
    time.sleep(0.05)
os._exit(0)
"""
    proc = subprocess.Popen([sys.executable, "-c", owner, str(marker)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = proc.communicate(timeout=30)
        assert proc.returncode == 0, (stdout, stderr)
        assert marker.exists(), "nested child never started"
        pid = int(marker.read_text())
        deadline = time.monotonic() + 10
        while psutil.pid_exists(pid) and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not psutil.pid_exists(pid), "grandchild escaped the gateway job"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        if marker.exists():
            pid = int(marker.read_text())
            if psutil.pid_exists(pid):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)

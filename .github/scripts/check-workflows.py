#!/usr/bin/env python3
"""Check the workflow files named on the command line: each parses as YAML, names its jobs, and every job
and step has the keys a workflow needs. Exit 0 when every file passes; exit 1 at the first fault, naming the file."""
import sys

import yaml

for name in sys.argv[1:]:
    path = ".github/workflows/" + name
    with open(path, encoding="utf-8") as handle:
        doc = yaml.safe_load(handle)
    assert isinstance(doc, dict) and "jobs" in doc, path
    jobs = sorted(doc["jobs"])
    assert jobs, path
    for job_name, job in doc["jobs"].items():
        assert "runs-on" in job or "uses" in job, path + ": " + job_name
        if "uses" in job:
            continue
        steps = job["steps"]
        assert steps, path + ": " + job_name
        for step in steps:
            assert ("run" in step) != ("uses" in step), path + ": " + job_name
            assert "run" in step or "uses" in step, path + ": a step with neither run nor uses: " + job_name
            assert "name" in step, path + ": a step without a name: " + job_name
    print(path + ": " + ", ".join(jobs))

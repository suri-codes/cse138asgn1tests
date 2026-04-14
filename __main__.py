#!/usr/bin/env python3

"""
HW1: TEST SCRIPT

Put this in the same directory as your Dockerfile.
Then, run it with `python3 test.py`.

This will build your image, create a container, then run tests to make sure it conforms to the spec.
If any test fails, it will explain what went wrong.

You may add your own tests by adding to the `tests` variable.
"""

import argparse
import os
import re
import sys
from datetime import datetime
from .tests.hello import hello_cluster
from .tests.put_and_get import put_and_get
from .tests.not_found import not_found
from .tests.update import update
from .tests.ping import (
    ping_returns_200,
    ping_returns_empty_body,
    ping_responds_within_timeout,
    ping_is_repeatable,
    ping_concurrent,
)
from .tests.view import (
    view_returns_200,
    view_returns_empty_body,
    view_responds_within_timeout,
    view_is_idempotent,
    view_data_persists_after_view_update,
)
from .tests.data import (
    put_returns_200,
    put_overwrite_returns_newer_value,
    put_durable_before_response,
    put_key_max_length,
    put_key_129_chars,
    put_key_all_numeric,
    put_key_all_alpha,
    put_key_mixed_with_dashes,
    put_key_empty,
    put_body_empty,
    put_body_all_printable_ascii,
    put_body_large,
    put_body_non_ascii,
    put_responds_within_5s,

    get_missing_key_returns_404,
    get_missing_key_body_is_empty,
    get_after_delete_is_not_tested,
    get_returns_200_after_put,
    get_returns_correct_value,
    get_returns_most_recent_value_after_overwrite,
    get_keys_are_independent,
    get_is_repeatable,
    get_empty_body_value,
    get_printable_ascii_value,
    get_large_value,
    get_key_all_numeric,
    get_key_all_alpha,
    get_key_mixed_with_dashes,
    get_key_max_length,
    get_key_empty,
    get_key_case_sensitive,)
from .utils.containers import ClusterConductor, ContainerBuilder
from .utils.test_case import TestCase
from .utils.util import Logger, global_logger, log
CONTAINER_IMAGE_ID = "kvstore-hw3-test"
TEST_GROUP_ID = "hw3"
tests = [
    TestCase("hello cluster", hello_cluster),
    TestCase("put and get", put_and_get),
    TestCase("updates", update),
    TestCase("not_found", not_found),
    TestCase("ping returns 200", ping_returns_200),
    TestCase("ping returns empty body", ping_returns_empty_body),
    TestCase("ping responds within timeout", ping_responds_within_timeout),
    TestCase("ping is repeatable", ping_is_repeatable),
    TestCase("ping concurrent", ping_concurrent),
    TestCase("view returns 200", view_returns_200),
    TestCase("view returns empty body", view_returns_empty_body),
    TestCase("view responds within timeout", view_responds_within_timeout),
    TestCase("view is idempotent", view_is_idempotent),
    TestCase("view data persists after view update", view_data_persists_after_view_update),
    # PUT /data/{key} — happy path
    TestCase("put returns 200", put_returns_200),
    TestCase("put overwrite returns newer value", put_overwrite_returns_newer_value),
    TestCase("put durable before response", put_durable_before_response),
    # PUT /data/{key} — key validation
    TestCase("put key max length", put_key_max_length),
    TestCase("put key 129 chars", put_key_129_chars),
    TestCase("put key all numeric", put_key_all_numeric),
    TestCase("put key all alpha", put_key_all_alpha),
    TestCase("put key mixed with dashes", put_key_mixed_with_dashes),
    TestCase("put key empty", put_key_empty),
    # PUT /data/{key} — body variants
    TestCase("put body empty", put_body_empty),
    TestCase("put body all printable ascii", put_body_all_printable_ascii),
    TestCase("put body large", put_body_large),
    TestCase("put body non ascii", put_body_non_ascii),
    # PUT /data/{key} — timing
    TestCase("put responds within 5s", put_responds_within_5s),

    # GET /data/{key} — 404 behaviour
    TestCase("get missing key returns 404", get_missing_key_returns_404),
    TestCase("get missing key body is empty", get_missing_key_body_is_empty),
    TestCase("get multiple missing keys all 404", get_after_delete_is_not_tested),
    # GET /data/{key} — 200 behaviour
    TestCase("get returns 200 after put", get_returns_200_after_put),
    TestCase("get returns correct value", get_returns_correct_value),
    TestCase("get returns most recent value after overwrite", get_returns_most_recent_value_after_overwrite),
    TestCase("get keys are independent", get_keys_are_independent),
    TestCase("get is repeatable", get_is_repeatable),
    # GET /data/{key} — value round-trip fidelity
    TestCase("get empty body value", get_empty_body_value),
    TestCase("get printable ascii value", get_printable_ascii_value),
    TestCase("get large value", get_large_value),
    # GET /data/{key} — key shape coverage
    TestCase("get key all numeric", get_key_all_numeric),
    TestCase("get key all alpha", get_key_all_alpha),
    TestCase("get key mixed with dashes", get_key_mixed_with_dashes),
    TestCase("get key max length", get_key_max_length),
    TestCase("get key empty", get_key_empty),
    TestCase("get key case sensitive", get_key_case_sensitive),]
class TestRunner:
    def __init__(
        self,
        project_dir: str,
        debug_output_dir: str,
        group_id=TEST_GROUP_ID,
        thread_id="0",
    ):
        self.project_dir = project_dir
        self.debug_output_dir = debug_output_dir
        # builder to build container image
        self.builder = ContainerBuilder(
            project_dir=project_dir, image_id=CONTAINER_IMAGE_ID
        )
        # network manager to mess with container networking
        self.conductor = ClusterConductor(
            group_id=group_id,
            thread_id=thread_id,
            base_image=CONTAINER_IMAGE_ID,
            external_port_base=9000,
            log=global_logger(),
        )

    def prepare_environment(self, build: bool = True) -> None:
        log("\n-- prepare_environment --")
        # build the container image
        if build:
            self.builder.build_image(log=global_logger())
        else:
            log("Skipping build")

        # aggressively clean up anything kvs-related
        # NOTE: this disallows parallel run processes, so turn it off for that
        self.conductor.cleanup_hanging(group_only=True)

    def cleanup_environment(self) -> None:
        log("\n-- cleanup_environment --")
        # destroy the cluster
        self.conductor.destroy_cluster()
        # aggressively clean up anything kvs-related
        self.conductor.cleanup_hanging(group_only=True)


timestamp = datetime.now().strftime("test_results/%Y_%m_%d_%H:%M:%S")
DEBUG_OUTPUT_DIR = os.path.join(os.getcwd(), timestamp)
os.makedirs(DEBUG_OUTPUT_DIR, exist_ok=True)
log(f"Debug output will be saved in: {DEBUG_OUTPUT_DIR}")


def create_test_dir(base_dir: str, test_set: str, test_name: str) -> str:
    test_set_dir = os.path.join(base_dir, test_set)
    os.makedirs(test_set_dir, exist_ok=True)
    test_dir = os.path.join(test_set_dir, test_name)
    os.makedirs(test_dir, exist_ok=True)
    return test_dir


"""
TEST SET: this list the test cases to run
add more tests by appending to this list
"""


TEST_SET = tests

FAIL_FAST = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--no-build",
        action="store_false",
        dest="build",
        help="skip building the container image",
    )
    parser.add_argument(
        "--run-all",
        action="store_true",
        help="run all tests instead of stopping at first failure. Note: this is currently broken due to issues with cleanup code",
    )
    parser.add_argument(
        "--group-id",
        default=TEST_GROUP_ID,
        help="Group Id (prepended to docker containers & networks) (useful for running two versions of the test suite in parallel)",
    )
    parser.add_argument(
        "--port-offset", type=int, default=1000, help="port offset for each test"
    )
    parser.add_argument("filter", nargs="?", help="filter tests by name")
    args = parser.parse_args()

    project_dir = os.getcwd()
    runner = TestRunner(
        project_dir=project_dir,
        debug_output_dir=DEBUG_OUTPUT_DIR,
        group_id=args.group_id,
        thread_id="0",
    )
    runner.prepare_environment(build=args.build)

    if args.filter is not None:
        test_filter = args.filter
        log(f"filtering tests by: {test_filter}")
        global TEST_SET
        TEST_SET = [t for t in TEST_SET if re.compile(test_filter).match(t.name)]

    if args.run_all:
        global FAIL_FAST
        FAIL_FAST = False

    log("\n== RUNNING TESTS ==")
    run_tests = []

    def run_test(test: TestCase, gid: str, thread_id: str, port_offset: int):
        log(f"\n== TEST: [{test.name}] ==\n")
        test_set_name = test.name.lower().split("_")[0]
        test_dir = create_test_dir(DEBUG_OUTPUT_DIR, test_set_name, test.name)
        log_file_path = os.path.join(test_dir, f"{test.name}.log")

        with open(log_file_path, "w") as log_file:
            log_file.write(f"Logs for test {test.name}\n")

            logger = Logger(files=(log_file, sys.stderr))
            conductor = ClusterConductor(
                group_id=gid,
                thread_id=f"{thread_id}",
                base_image=CONTAINER_IMAGE_ID,
                external_port_base=9000 + port_offset,
                log=logger,
            )
            score, reason = test.execute(conductor, test_dir, log=logger)

            # Save logs or any other output to test_dir
            run_tests.append(test)
            logger("\n")
            if score:
                logger(f"✓ PASSED {test.name}")
            else:
                logger(f"✗ FAILED {test.name}: {reason}")
            return score

    print("Running tests sequentially")
    for test in TEST_SET:
        if not run_test(test, gid=args.group_id, thread_id="0", port_offset=0):
            if not args.run_all:
                print("--run-all not set, stopping at first failure")
                break

    summary_log = os.path.join(DEBUG_OUTPUT_DIR, "summary.log")
    with open(summary_log, "w") as log_file:
        logger = Logger(files=(log_file, sys.stderr))
        logger("\n== TEST SUMMARY ==\n")
        for test in run_tests:
            logger(f"  - {test.name}: {'✓' if test.score else '✗'}\n")

    runner.cleanup_environment()


if __name__ == "__main__":
    main()

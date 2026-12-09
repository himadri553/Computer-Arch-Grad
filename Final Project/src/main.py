"""Command-line entry point.

Examples (run from the project folder):
  python src/main.py programs/b1_array_sum.hex              pipeline run (default)
  python src/main.py -functional programs/b1_array_sum.hex  one instruction at a time
  python src/main.py -selfcheck programs/b1_array_sum.hex   compare both engines
  python src/main.py -trace programs/b1_array_sum.hex       per-cycle pipeline diagram

Exit codes: 0 ok, 1 self-check mismatch, 2 bad input or option, 3 run error.

TODO:
- Write up
- Presentation
- Check for program correctness

"""

import argparse
import sys

from decoder import DecodeError
from functional import FunctionalCPU, FunctionalError
from loader import LoadError, load_program
from pipeline import PipelineCPU, PipelineError
from report import format_run
from selfcheck import format_selfcheck, run_engine, selfcheck

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_BAD_INPUT = 2
EXIT_RUN_ERROR = 3


def build_parser():
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Run a program on the tiny load/store RISC simulator.",
    )
    parser.add_argument("program", help="machine-code file (.hex)")
    engine = parser.add_mutually_exclusive_group()
    engine.add_argument("-functional", action="store_true",
                        help="run one whole instruction at a time")
    engine.add_argument("-pipeline", action="store_true",
                        help="run the five-stage pipeline (default)")
    parser.add_argument("-trace", action="store_true",
                        help="print a per-cycle pipeline diagram")
    parser.add_argument("-selfcheck", action="store_true",
                        help="run both engines and compare their results")
    parser.add_argument("-limit", type=int, default=100_000,
                        help="maximum cycles (or steps) before giving up")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.trace and args.functional:
        print("error: -trace shows the pipeline, so it cannot be used with -functional",
              file=sys.stderr)
        return EXIT_BAD_INPUT

    try:
        program = load_program(args.program)
    except (LoadError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_BAD_INPUT

    try:
        if args.selfcheck:
            result = selfcheck(program, args.limit)
            print(format_selfcheck(result))
            return EXIT_OK if result.ok else EXIT_MISMATCH

        if args.trace:
            try:
                from trace import render_trace
            except ImportError:
                print("error: -trace needs src/trace.py, which is not written yet",
                      file=sys.stderr)
                return EXIT_BAD_INPUT
            print(render_trace(program, args.limit))
            return EXIT_OK

        if args.functional:
            cpu = run_engine(program, FunctionalCPU, args.limit)
            print(format_run(program, "functional", cpu.state()))
        else:
            cpu = run_engine(program, PipelineCPU, args.limit)
            print(format_run(program, "pipeline", cpu.state(), cpu.cycles))
        return EXIT_OK

    except (FunctionalError, PipelineError, DecodeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_RUN_ERROR


if __name__ == "__main__":
    sys.exit(main())

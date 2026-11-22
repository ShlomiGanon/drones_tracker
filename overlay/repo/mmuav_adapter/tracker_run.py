"""Run the authors' MMA-SORT on one staged sequence.

    python -m mmuav_adapter.tracker_run --data-path <data\\work\\w<id>> [options]

Normally called by scripts\\run_video.py. Imports the authors'
tools\\masort-multi2-event.py as a module and calls their own
process_sequences() -> main() -> image_track(); the tracking loop is not replaced.

Our own options (never passed to the authors' parser):
    --variant defconv|stn   --weights-dir DIR   --output-root DIR
"""
import argparse
import sys
import traceback


def make_parser():
    p = argparse.ArgumentParser(
        prog="python -m mmuav_adapter.tracker_run",
        description="Run the authors' MMA-SORT (unchanged) on a staged sequence <data-path>\\test\\seq01\\.",
    )
    p.add_argument("--data-path", required=True, help="staging folder holding test\\seq01\\{rgb_frame,ir_frame,event_frame}")
    p.add_argument("--variant", choices=["defconv", "stn"], default="defconv", help="checkpoint: DefConv (default) or STN")
    p.add_argument("--weights-dir", default=None, help="weights folder (default: MMUAV_WEIGHTS_DIR or <repo>\\weights)")
    p.add_argument("--output-root", default=None, help="where the authors' code writes (exp.output_dir); default <data-path>\\authors_output")
    p.add_argument("--use-event", action="store_true", help="real event frames are staged: pass --use_event_3")
    p.add_argument("--device", choices=["auto", "gpu", "cpu"], default="auto")
    p.add_argument("--fp16", action="store_true", help="half precision (GPU only)")
    p.add_argument("--print-argv", action="store_true", help="only print the argv for the authors' parser, after checking it")
    p.add_argument("--mock-detector", action="store_true", help=argparse.SUPPRESS)
    return p


def main(argv=None):
    from mmuav_adapter import shims

    shims.install()
    a = make_parser().parse_args(argv)
    from mmuav_adapter import runtime

    try:
        if a.print_argv:
            mod = runtime.load_authors_module()
            args = runtime.build_authors_argv(a.data_path, a.variant, a.use_event, runtime.resolve_device(a.device), a.fp16)
            runtime.check_flags_with_authors_parser(mod, args)
            print("accepted by the authors' parser:", " ".join(args[1:]))
            return 0
        res = runtime.run_authors_tracker(
            a.data_path, variant=a.variant, use_event=a.use_event, device=a.device, fp16=a.fp16,
            weights_dir=a.weights_dir, output_root=a.output_root, mock_detector=a.mock_detector,
        )
        for k, v in res.items():
            print(f"MMUAV_RESULT {k}={v}")
        return 0
    except Exception as e:  # keep the full error visible
        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Entry point of the built app (M4). With no arguments it opens the window.

``AudioSequencer --repair <show file> <show id> <new mix>`` repairs headless and saves the copy
beside the New Mix (D-055). It exists so CI and the build tests can prove a build repairs a show
without a Python environment; it is not a user feature.
"""
import sys


def headless_repair(show: str, show_id: str, new_mix: str) -> int:
    from audiosequencer import repair
    from audiosequencer.refusals import Refusal
    try:
        saved = repair.save_repaired(repair.repair(show, int(show_id), new_mix))
    except Refusal as refusal:
        _say(str(refusal), sys.stderr)
        return 1
    _say(f"{saved.path}\n{saved.report_path}", sys.stdout)
    return 0


def _say(text: str, stream) -> None:
    if stream is not None:  # a windowed Windows build has no console streams
        print(text, file=stream)


def run(argv: list[str]) -> int:
    if len(argv) == 4 and argv[0] == "--repair":
        return headless_repair(*argv[1:])
    from audiosequencer.gui.app import main
    return main()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))

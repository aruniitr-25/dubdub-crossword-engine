"""Play the trained creator on three unseen days: python scripts/generate_final.py --submission 2027-01-03"""
from crossword_engine.cli import parser, setup
from crossword_engine.pipeline import Engine, schedule

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument("--only", type=int, choices=[1, 2, 3], action="append", help="just this puzzle (repeatable)")
    p.add_argument("--skip-untrained", action="store_true", help="skip the comparison with untrained policy v0")
    args = p.parse_args()
    settings, out = setup(args)
    Engine(settings, out).finals(schedule(args.submission)[1], not args.skip_untrained, set(args.only or []))
    print((out / "final_report.md").read_text())

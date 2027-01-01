"""Run all five training rounds, unattended: python scripts/train.py --submission 2027-01-03"""
from crossword_engine.cli import parser, setup
from crossword_engine.pipeline import Engine, schedule

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument("--resume", action="store_true", help="continue an interrupted run")
    args = p.parse_args()
    settings, out = setup(args)
    Engine(settings, out).train(schedule(args.submission)[0], resume=args.resume)
    print((out / "training_report.md").read_text())

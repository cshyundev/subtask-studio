import argparse
import json
from . import evaluate_video, save_report


def main():
    cli = argparse.ArgumentParser(description='Compare ground truth with a prediction JSON.')
    cli.add_argument('ground_truth')
    cli.add_argument('prediction')
    cli.add_argument('--html', help='Write an interactive report to this file')
    args = cli.parse_args()
    try:
        print(json.dumps(evaluate_video(args.ground_truth, args.prediction), indent=2))
        if args.html:
            save_report(args.ground_truth, args.prediction, args.html)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()

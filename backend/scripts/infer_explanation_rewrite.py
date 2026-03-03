import argparse
import json

from backend.app.services.explanation_rewrite_service import generate_rewritten_explanation


def parse_args():
    parser = argparse.ArgumentParser(description="Inference for explanation rewrite T5-small model")
    parser.add_argument("--normalized_explanation", required=True, help="Normalized medication safety explanation")
    parser.add_argument("--target_role", required=True, choices=["patient", "pharmacist", "doctor"])
    parser.add_argument(
        "--style_constraints",
        nargs="*",
        default=[],
        help="Optional style constraints, e.g. plain-language concise",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    result = generate_rewritten_explanation(
        normalized_explanation=args.normalized_explanation,
        target_role=args.target_role,
        style_constraints=args.style_constraints,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

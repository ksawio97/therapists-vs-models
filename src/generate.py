import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv

from utils.data import LLM_ANSWERS_FILE, LLM_ANSWERS_TEST_FILE, ROOT, choose_questions, get_dataset_df, load_config
from utils.generation import GenerationHandler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="use generation_test settings")
    parser.add_argument("--output", type=Path, help=f"output JSON file (default: {LLM_ANSWERS_FILE.relative_to(ROOT)}, "
                                                    f"with --test: {LLM_ANSWERS_TEST_FILE.relative_to(ROOT)})")
    parser.add_argument("--limit", type=int, help="only the first N questions (with --test: generation_test.n_questions)")
    args = parser.parse_args()

    # libraries stay at WARNING (httpx logs every request at INFO); our own logs, incl. API retries, at INFO
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("utils").setLevel(logging.INFO)
    load_dotenv()  # API keys from .env
    cfg = load_config()
    topic = cfg["data"]["topic"]
    gen = cfg["generation_test" if args.test else "generation"]
    out_file = args.output or (LLM_ANSWERS_TEST_FILE if args.test else LLM_ANSWERS_FILE)

    questions = choose_questions(get_dataset_df(), topic)
    limit = args.limit or gen.get("n_questions")
    if limit:
        questions = questions.head(limit)

    GenerationHandler(gen, topic, cfg["seed"]).run(questions, out_file)


if __name__ == "__main__":
    main()

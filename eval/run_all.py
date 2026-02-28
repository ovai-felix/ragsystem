"""Run the complete evaluation suite.

Usage:
    python -m eval.run_all [--skip-dataset] [--skip-retrieval] [--skip-generation] [--skip-latency]
"""

import argparse
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Run complete evaluation suite")
    parser.add_argument("--skip-dataset", action="store_true", help="Skip dataset generation")
    parser.add_argument("--skip-retrieval", action="store_true", help="Skip retrieval eval")
    parser.add_argument("--skip-generation", action="store_true", help="Skip generation eval")
    parser.add_argument("--skip-latency", action="store_true", help="Skip latency benchmark")
    parser.add_argument("--sample", type=int, default=0, help="Sample size for generation eval")
    parser.add_argument("--max-chunks", type=int, default=40, help="Max chunks for dataset generation")
    parser.add_argument("--latency-queries", type=int, default=20, help="Num queries for latency bench")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    Path("eval/results").mkdir(parents=True, exist_ok=True)
    dataset_path = "eval/dataset/eval_dataset.json"

    # Step 1: Dataset generation
    if not args.skip_dataset:
        if not Path(dataset_path).exists():
            logger.info("=== Step 1: Generating evaluation dataset ===")
            from eval.dataset.generate_synthetic import (
                Generator,
                VectorStore,
                deduplicate,
                generate_pairs_for_chunk,
                load_chunks_from_chromadb,
            )
            import json

            cache_dir = Path("eval/dataset/.cache")
            cache_dir.mkdir(parents=True, exist_ok=True)

            chunks = load_chunks_from_chromadb(args.max_chunks)
            generator = Generator()
            all_pairs = []
            for i, chunk in enumerate(chunks):
                logger.info("Processing chunk %d/%d", i + 1, len(chunks))
                pairs = generate_pairs_for_chunk(chunk, generator, cache_dir)
                all_pairs.extend(pairs)

            all_pairs = deduplicate(all_pairs)

            manual_path = Path("eval/dataset/manual_cases.json")
            if manual_path.exists():
                manual = json.loads(manual_path.read_text())
                all_pairs.extend(manual)

            Path(dataset_path).write_text(json.dumps(all_pairs, indent=2))
            logger.info("Dataset: %d Q&A pairs", len(all_pairs))
        else:
            logger.info("=== Step 1: Dataset already exists, skipping ===")
    else:
        logger.info("=== Step 1: Skipped (--skip-dataset) ===")

    # Step 2: Retrieval evaluation
    if not args.skip_retrieval:
        logger.info("=== Step 2: Running retrieval evaluation ===")
        from eval.run_retrieval_eval import run_retrieval_eval
        run_retrieval_eval(dataset_path)
    else:
        logger.info("=== Step 2: Skipped (--skip-retrieval) ===")

    # Step 3: Generation evaluation
    if not args.skip_generation:
        logger.info("=== Step 3: Running generation evaluation ===")
        from eval.run_generation_eval import run_generation_eval
        run_generation_eval(dataset_path, sample=args.sample)
    else:
        logger.info("=== Step 3: Skipped (--skip-generation) ===")

    # Step 4: Latency benchmark
    if not args.skip_latency:
        logger.info("=== Step 4: Running latency benchmark ===")
        from eval.run_latency_bench import run_latency_bench
        run_latency_bench(dataset_path, num_queries=args.latency_queries)
    else:
        logger.info("=== Step 4: Skipped (--skip-latency) ===")

    # Step 5: Report generation
    logger.info("=== Step 5: Generating report ===")
    from eval.report import generate_report
    generate_report()

    logger.info("=== Evaluation complete! See eval/results/report.md ===")


if __name__ == "__main__":
    main()

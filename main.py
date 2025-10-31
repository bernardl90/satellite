import argparse
import logging

def main():
    """Main entry point for the leak detection pipeline."""
    parser = argparse.ArgumentParser(description="Water Pipe Leak Detection from Satellite Imagery")
    parser.add_argument("--config", type=str, required=True, help="Path to the configuration YAML file.")
    parser.add_argument("--kml", type=str, required=True, help="Path to the input KML file.")
    parser.add_argument("--start_date", type=str, default="auto", help="Start date in YYYY-MM-DD format.")
    parser.add_argument("--end_date", type=str, default="auto", help="End date in YYYY-MM-DD format.")
    parser.add_argument("--use_gee", action="store_true", default=True, help="Use Google Earth Engine (default).")
    parser.add_argument("--no-gee", dest="use_gee", action="store_false", help="Do not use Google Earth Engine.")
    parser.add_argument("--use_optical", action="store_true", default=True, help="Include optical data (default).")
    parser.add_argument("--no-optical", dest="use_optical", action="store_false", help="Do not include optical data.")
    parser.add_argument("--cache_dir", type=str, default=".cache", help="Path to the cache directory.")
    parser.add_argument("--debug", action="store_true", help="Set to true for detailed logging.")

    args = parser.parse_args()

    # Setup logging
    from src.utils.logging import setup_logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    setup_logging(log_level)

    # Load configuration
    from src.configs.loader import load_config
    config = load_config(args.config)

    logging.info("Starting leak detection pipeline...")

    # --- 1. Ingestion ---
    from src.ingest.main import process_kml_to_segments
    segments_gdf, aoi = process_kml_to_segments(
        kml_path=args.kml,
        segment_min_length_m=config['geometry']['segment_min_length_m'],
        pipe_buffer_m=config['geometry']['pipe_buffer_m'],
        aoi_buffer_m=500 # Fixed as per spec
    )

    # --- 2. Time Windows & Rain Filtering ---
    from src.preprocess.main import _define_time_windows
    from src.rain.main import get_valid_dates
    base_start, base_end, recent_start, recent_end = _define_time_windows(config)

    valid_dates_base = get_valid_dates(config, base_start, base_end, aoi)
    valid_dates_recent = get_valid_dates(config, recent_start, recent_end, aoi)

    # --- 3. Preprocessing (Composites) ---
    from src.preprocess.main import generate_composites
    base_median, recent_median, base_std_dev = generate_composites(
        config, aoi, valid_dates_base, valid_dates_recent
    )
    if base_median is None:
        logging.critical("Failed to generate composites. Exiting.")
        return

    # --- 4. Feature Engineering & Masking ---
    from src.features.anomaly import calculate_anomaly
    from src.features.masks import apply_masks
    from src.features.age import calculate_age_features

    diff_db, z_score = calculate_anomaly(base_median, recent_median, base_std_dev)
    masked_z_score = apply_masks(z_score, config, aoi, use_gee=args.use_gee)
    segments_gdf = calculate_age_features(segments_gdf, config, recent_end)

    # --- 5. Detection & Scoring ---
    from src.detect.main import run_detection
    classified_gdf, pois_gdf = run_detection(
        segments_gdf, masked_z_score, diff_db, config
    )

    # --- 6. Export ---
    from src.export.main import export_results
    export_results(classified_gdf, pois_gdf, config)

    logging.info("Pipeline finished successfully.")


if __name__ == "__main__":
    main()

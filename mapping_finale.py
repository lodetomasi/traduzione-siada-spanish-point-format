#!/usr/bin/env python3
"""
SIAE Works Mapper - Production Version
Converts SIAE musical work data from Parquet to JSON format according to CLAUDE.md specifications.

This is the consolidated and optimized version of the mapping script.
"""

import json
import logging
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

import polars as pl


class Config:
    """Application configuration"""
    PARQUET_FILE = "work_database_sample_1000.parquet"
    GROUND_TRUTH_FILE = "WORK_DATABASE_Full_05_05_2025_def_head_1000.json"
    OUTPUT_FILE = "all_works_mapped.json"
    LOG_LEVEL = "INFO"


class WorkMapper:
    """Main work mapping logic according to CLAUDE.md rules"""

    def __init__(self):
        self.stats = defaultdict(int)

    def clean_none_value(self, value: Any) -> str:
        """Convert None and 'None' string to empty string"""
        if value is None or value == 'None':
            return ""
        return str(value).strip()

    def build_full_name(self, first_name: Any, last_name: Any) -> str:
        """Build full name from first and last name components"""
        first = self.clean_none_value(first_name)
        last = self.clean_none_value(last_name)

        if first and last:
            return f"{first} {last}"
        elif last:
            return last
        elif first:
            return first
        else:
            return ""

    def build_reference(self, sottoconto_dem: str, sottoconto_drm: str) -> Optional[str]:
        """Build Reference field from Sottoconto DEM and DRM values"""
        dem = sottoconto_dem if sottoconto_dem and sottoconto_dem != 'None' else ''
        drm = sottoconto_drm if sottoconto_drm and sottoconto_drm != 'None' else ''

        if not dem and not drm:
            return None
        if dem == drm:
            return dem
        if dem and drm:
            return f"DEM:{dem}|DRM:{drm}"
        return dem or drm

    def process_contributor(self, record: Dict) -> Dict:
        """Process a single contributor record"""
        self.stats['contributors_processed'] += 1

        full_name = self.build_full_name(
            record.get('FIRST NAME'),
            record.get('LAST NAME')
        )

        reference = self.build_reference(
            record.get('Sottoconto DEM', ''),
            record.get('Sottoconto DRM', '')
        )

        # Handle SIAE NUMBER - convert "None" string to None
        siae_number = record.get('SIAE NUMBER')
        if siae_number == 'None':
            siae_number = None

        return {
            "FullName": full_name,
            "Type": record.get('ROLE'),  # Keep original value (EO, CO, AO, etc.)
            "IpiNumber": str(record['NAME NUMBER']) if record.get('NAME NUMBER') else None,
            "AccountNumber": str(siae_number) if siae_number else None,
            "Reference": reference,
            "PerformingShare": record.get('Dem', '0'),
            "MechanicalShare": record.get('Drm', '0')
        }

    def map_work(self, work_records: List[Dict]) -> Optional[Dict]:
        """Map a complete work from multiple records"""
        if not work_records:
            return None

        first_record = work_records[0]

        output = {
            "WorkNumbers": [],
            "WorkNames": [],
            "Contributors": [],
            "WorkTerritorySpecificInfo": []
        }

        # Map WorkNumbers - WORK CODE
        work_code = first_record.get('WORK CODE')
        if work_code:
            output["WorkNumbers"].append({
                "Number": work_code,
                "Type": "WORK_CODE"
            })
            self.stats['work_codes_mapped'] += 1

        # Map WorkNumbers - ISWC (if exists)
        iswc = first_record.get('ISWC')
        if iswc:
            output["WorkNumbers"].append({
                "Number": iswc,
                "Type": "ISWC"
            })
            self.stats['iswcs_mapped'] += 1

        # Map WorkNames
        title = first_record.get('TITLE', '')
        if title:
            title = title.strip('"')  # Remove quotes if present
            output["WorkNames"].append({
                "Name": title,
                "Type": "OT",
                "LanguageCode": "IT"
            })
            self.stats['titles_mapped'] += 1

        # Map WorkTerritorySpecificInfo
        work_state = first_record.get('WORK STATE')
        if work_state == 'None':
            work_state = None

        output["WorkTerritorySpecificInfo"].append({
            "WorkStatus": work_state
        })

        # Map all Contributors
        for record in work_records:
            contributor = self.process_contributor(record)
            output["Contributors"].append(contributor)

        self.stats['works_mapped'] += 1
        return output

    def process_all_works(self, df: pl.DataFrame) -> Dict[str, Dict]:
        """Process all works from DataFrame"""
        # Group records by WORK CODE
        works_dict = defaultdict(list)
        for record in df.to_dicts():
            works_dict[record['WORK CODE']].append(record)

        # Process each work
        results = {}
        for work_code, records in works_dict.items():
            work = self.map_work(records)
            if work:
                results[work_code] = work

        return results


class DataHandler:
    """Handle data loading and saving operations"""

    @staticmethod
    def load_parquet(filepath: str) -> pl.DataFrame:
        """Load data from Parquet file"""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Parquet file not found: {filepath}")

        logging.info(f"Loading parquet: {filepath}")
        return pl.read_parquet(filepath)

    @staticmethod
    def load_ground_truth(filepath: str) -> Dict[str, List[Dict]]:
        """Load and group ground truth data"""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Ground truth file not found: {filepath}")

        logging.info(f"Loading ground truth: {filepath}")
        with open(filepath, 'r', encoding='utf-8') as f:
            records = json.load(f)

        # Group by WORK CODE
        grouped = defaultdict(list)
        for record in records:
            grouped[record['WORK CODE']].append(record)

        return dict(grouped)

    @staticmethod
    def save_results(results: Dict, filepath: str) -> None:
        """Save results to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        logging.info(f"💾 Results saved to: {filepath}")


class Validator:
    """Validation and comparison utilities"""

    @staticmethod
    def compare_with_ground_truth(
        processed: Dict[str, Dict],
        ground_truth: Dict[str, List[Dict]]
    ) -> Tuple[bool, Dict[str, Any]]:
        """Compare processed results with ground truth"""
        processed_codes = set(processed.keys())
        ground_truth_codes = set(ground_truth.keys())
        common_codes = processed_codes & ground_truth_codes

        stats = {
            'processed_count': len(processed_codes),
            'ground_truth_count': len(ground_truth_codes),
            'common_count': len(common_codes),
            'only_in_processed': list(processed_codes - ground_truth_codes)[:5],
            'only_in_ground_truth': list(ground_truth_codes - processed_codes)[:5],
            'coverage': (len(common_codes) / len(ground_truth_codes) * 100) if ground_truth_codes else 0
        }

        # Consider successful if coverage >= 99%
        success = stats['coverage'] >= 99.0
        return success, stats

    @staticmethod
    def validate_work(work: Dict) -> List[str]:
        """Validate a single work structure"""
        errors = []

        # Check required fields
        if not work.get('WorkNumbers'):
            errors.append("Missing WorkNumbers")
        if not work.get('WorkNames'):
            errors.append("Missing WorkNames")
        if not work.get('Contributors'):
            errors.append("Missing Contributors")

        # Validate contributors
        for i, contrib in enumerate(work.get('Contributors', [])):
            if not contrib.get('Type'):
                errors.append(f"Contributor {i}: missing Type")
            if not (contrib.get('IpiNumber') or contrib.get('AccountNumber')):
                errors.append(f"Contributor {i}: missing both IpiNumber and AccountNumber")

        return errors


def print_statistics(comparison_stats: Dict, mapper_stats: Dict, total_records: int):
    """Print processing statistics"""
    print("\n" + "=" * 80)
    print("📊 PROCESSING STATISTICS")
    print("=" * 80)

    print(f"\nInput Data:")
    print(f"  Total records in parquet: {total_records}")
    print(f"  Unique works found: {comparison_stats['processed_count']}")

    print(f"\nMapping Results:")
    print(f"  Works successfully mapped: {mapper_stats['works_mapped']}")
    print(f"  Work codes mapped: {mapper_stats['work_codes_mapped']}")
    print(f"  ISWCs mapped: {mapper_stats['iswcs_mapped']}")
    print(f"  Titles mapped: {mapper_stats['titles_mapped']}")
    print(f"  Total contributors processed: {mapper_stats['contributors_processed']}")

    if mapper_stats['works_mapped'] > 0:
        avg_contributors = mapper_stats['contributors_processed'] / mapper_stats['works_mapped']
        print(f"  Average contributors per work: {avg_contributors:.1f}")

    print(f"\nValidation Against Ground Truth:")
    print(f"  Ground truth works: {comparison_stats['ground_truth_count']}")
    print(f"  Works in common: {comparison_stats['common_count']}")
    print(f"  Coverage: {comparison_stats['coverage']:.1f}%")

    if comparison_stats['only_in_processed']:
        print(f"  ⚠️ Works only in processed: {len(comparison_stats['only_in_processed'])}")
    if comparison_stats['only_in_ground_truth']:
        print(f"  ⚠️ Works only in ground truth: {len(comparison_stats['only_in_ground_truth'])}")


def print_sample_validation(results: Dict, num_samples: int = 3):
    """Print sample work validation"""
    print("\n" + "=" * 80)
    print("📋 SAMPLE WORK VALIDATION")
    print("=" * 80)

    validator = Validator()
    samples = list(results.items())[:num_samples]

    for work_code, work_data in samples:
        print(f"\nWork: {work_code}")

        if work_data.get('WorkNames'):
            print(f"  Title: {work_data['WorkNames'][0]['Name']}")

        print(f"  Contributors: {len(work_data.get('Contributors', []))}")

        if work_data.get('Contributors'):
            first_contrib = work_data['Contributors'][0]
            print(f"  First contributor: {first_contrib['FullName']} ({first_contrib['Type']})")

        errors = validator.validate_work(work_data)
        if errors:
            print(f"  ⚠️ Validation errors: {', '.join(errors)}")
        else:
            print(f"  ✅ Validation passed")


def setup_logging(log_level: str):
    """Configure logging"""
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def main():
    """Main execution function"""
    try:
        # Setup
        setup_logging(Config.LOG_LEVEL)

        print("=" * 80)
        print("SIAE WORKS MAPPER - PRODUCTION VERSION")
        print("=" * 80)

        # Initialize components
        mapper = WorkMapper()
        data_handler = DataHandler()
        validator = Validator()

        # Load and process data
        print("\n📂 Loading data...")
        df = data_handler.load_parquet(Config.PARQUET_FILE)
        total_records = len(df)
        print(f"  Loaded {total_records} records")

        print("\n⚙️ Processing works...")
        results = mapper.process_all_works(df)
        print(f"  Processed {len(results)} unique works")

        # Validate against ground truth
        print("\n🔍 Validating against ground truth...")
        ground_truth = data_handler.load_ground_truth(Config.GROUND_TRUTH_FILE)
        success, comparison_stats = validator.compare_with_ground_truth(results, ground_truth)

        # Print statistics
        print_statistics(comparison_stats, mapper.stats, total_records)

        # Sample validation
        print_sample_validation(results)

        # Save results
        print("\n💾 Saving results...")
        data_handler.save_results(results, Config.OUTPUT_FILE)
        print(f"  Output saved to: {Config.OUTPUT_FILE}")

        # Final status
        print("\n" + "=" * 80)
        if success:
            print("✅ PROCESSING COMPLETED SUCCESSFULLY!")
        else:
            print("⚠️ PROCESSING COMPLETED WITH WARNINGS")
        print("=" * 80)

        return 0 if success else 1

    except Exception as e:
        logging.error(f"❌ Fatal error: {str(e)}", exc_info=True)
        print(f"\n❌ ERROR: {str(e)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
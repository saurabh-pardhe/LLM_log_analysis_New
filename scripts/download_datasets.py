#!/usr/bin/env python3
"""
Download LogHub datasets script.

Downloads log datasets from LogHub (Zenodo) and extracts them to the datasets/raw directory.

Cross-platform: Works on Windows, macOS, and Linux.
Uses Python libraries (requests, zipfile, tarfile) instead of system commands.
"""

import argparse
import logging
import sys
from pathlib import Path
import zipfile
import tarfile
import requests

# Optional progress bar support
try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Zenodo base URL for LogHub datasets
ZENODO_BASE_URL = "https://zenodo.org/records/8196385/files"

# Dataset configurations
DATASETS = {
    'apache': {
        'url': f"{ZENODO_BASE_URL}/Apache.tar.gz?download=1",
        'filename': 'Apache.tar.gz',
        'extract_to': 'apache',
        'size': '4.9 MB'
    },
    'linux': {
        'url': f"{ZENODO_BASE_URL}/Linux.tar.gz?download=1",
        'filename': 'Linux.tar.gz',
        'extract_to': 'linux',
        'size': '2.2 MB'
    },
    'zookeeper': {
        'url': f"{ZENODO_BASE_URL}/Zookeeper.tar.gz?download=1",
        'filename': 'Zookeeper.tar.gz',
        'extract_to': 'zookeeper',
        'size': '9.9 MB'
    },
    'android': {
        'url': f"{ZENODO_BASE_URL}/Android_v1.zip?download=1",
        'filename': 'Android_v1.zip',
        'extract_to': 'android',
        'size': '184 MB'
    },
    'hdfs': {
        'url': f"{ZENODO_BASE_URL}/HDFS_v1.zip?download=1",
        'filename': 'HDFS_v1.zip',
        'extract_to': 'hdfs',
        'size': '1.7 GB'
    },
    'spark': {
        'url': f"{ZENODO_BASE_URL}/Spark.tar.gz?download=1",
        'filename': 'Spark.tar.gz',
        'extract_to': 'spark',
        'size': '2.7 GB'
    }
}


def download_file(url: str, output_path: Path) -> bool:
    """
    Download a file using requests (cross-platform).
    
    Args:
        url: URL to download from
        output_path: Path to save the file
        
    Returns:
        True if successful, False otherwise
    """
    try:
        logger.info(f"Downloading {output_path.name}...")
        
        # Stream download with progress bar
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        # Get file size if available
        total_size = int(response.headers.get('content-length', 0))
        
        # Download with progress bar
        with open(output_path, 'wb') as f:
            if total_size > 0 and HAS_TQDM:
                # Use tqdm for progress if available
                with tqdm(total=total_size, unit='B', unit_scale=True, desc=output_path.name) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
            else:
                # Download without progress bar (tqdm not available or no content-length)
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        
        logger.info(f"Downloaded {output_path.name}")
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to download {output_path.name}: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error downloading {output_path.name}: {e}")
        return False


def extract_archive(archive_path: Path, extract_to: Path) -> bool:
    """
    Extract an archive file (cross-platform using Python libraries).
    
    Args:
        archive_path: Path to archive file
        extract_to: Directory to extract to
        
    Returns:
        True if successful, False otherwise
    """
    try:
        extract_to.mkdir(parents=True, exist_ok=True)
        
        if archive_path.suffix == '.zip':
            logger.info(f"Extracting {archive_path.name}...")
            with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                # Extract all files
                zip_ref.extractall(extract_to)
                # Log number of files extracted
                file_count = len(zip_ref.namelist())
                logger.info(f"Extracted {file_count} file(s) to {extract_to}")
                
        elif archive_path.suffix in ['.tar.gz', '.tgz']:
            logger.info(f"Extracting {archive_path.name}...")
            with tarfile.open(archive_path, 'r:gz') as tar_ref:
                # Extract all files
                tar_ref.extractall(extract_to)
                # Log number of files extracted
                members = tar_ref.getmembers()
                file_count = len([m for m in members if m.isfile()])
                logger.info(f"Extracted {file_count} file(s) to {extract_to}")
        else:
            logger.error(f"Unsupported archive format: {archive_path.suffix}")
            return False
        
        logger.info(f"Extraction complete: {extract_to}")
        return True
    except zipfile.BadZipFile as e:
        logger.error(f"Invalid ZIP file {archive_path.name}: {e}")
        return False
    except tarfile.TarError as e:
        logger.error(f"Invalid TAR file {archive_path.name}: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to extract {archive_path.name}: {e}")
        return False


def download_dataset(dataset_name: str, datasets_dir: Path, skip_existing: bool = True) -> bool:
    """
    Download and extract a single dataset.
    
    Args:
        dataset_name: Name of the dataset
        datasets_dir: Base directory for datasets
        skip_existing: Skip if dataset already exists
        
    Returns:
        True if successful, False otherwise
    """
    if dataset_name not in DATASETS:
        logger.error(f"Unknown dataset: {dataset_name}")
        logger.info(f"Available datasets: {', '.join(DATASETS.keys())}")
        return False
    
    config = DATASETS[dataset_name]
    extract_dir = datasets_dir / 'raw' / config['extract_to']
    
    # Check if already downloaded
    if skip_existing and extract_dir.exists():
        log_files = list(extract_dir.glob("*.log"))
        if log_files:
            logger.info(f"Dataset {dataset_name} already exists in {extract_dir}, skipping...")
            return True
    
    # Create temp directory for download
    temp_dir = datasets_dir / 'raw' / '.tmp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    archive_path = temp_dir / config['filename']
    
    # Download
    if not download_file(config['url'], archive_path):
        return False
    
    # Extract
    if not extract_archive(archive_path, extract_dir):
        return False
    
    # Clean up archive
    archive_path.unlink()
    
    logger.info(f"Successfully installed {dataset_name} dataset ({config['size']})")
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Download LogHub datasets from Zenodo",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument(
        '--datasets',
        nargs='+',
        choices=list(DATASETS.keys()) + ['all'],
        default=['all'],
        help='Datasets to download (default: all)'
    )
    
    parser.add_argument(
        '--dir',
        type=str,
        default='datasets',
        help='Base directory for datasets'
    )
    
    parser.add_argument(
        '--force',
        action='store_true',
        help='Re-download even if dataset already exists'
    )
    
    args = parser.parse_args()
    
    datasets_dir = Path(args.dir)
    datasets_dir.mkdir(parents=True, exist_ok=True)
    
    # Determine which datasets to download
    if 'all' in args.datasets:
        datasets_to_download = list(DATASETS.keys())
    else:
        datasets_to_download = args.datasets
    
    logger.info(f"Downloading {len(datasets_to_download)} dataset(s): {', '.join(datasets_to_download)}")
    
    success_count = 0
    for dataset_name in datasets_to_download:
        if download_dataset(dataset_name, datasets_dir, skip_existing=not args.force):
            success_count += 1
    
    logger.info(f"\nCompleted: {success_count}/{len(datasets_to_download)} datasets downloaded successfully")
    
    if success_count < len(datasets_to_download):
        sys.exit(1)


if __name__ == "__main__":
    main()


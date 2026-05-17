import subprocess
import sys
import os
import time
from helper_crawler.scrap_logger import ScrapperLogger

def run_crawler(platform, region, crawler_type,logger,con_threads=5, max_retries=3):
    """
    Run a crawler script for a specific platform, region, and crawler type, with capabilities
    for retrying upon failure. The function executes the script in a subprocess while ensuring
    retries in case of errors, with an exponential backoff strategy between attempts. The current
    working directory is temporarily changed to the script's directory during execution.

    Arguments:
        platform (str): The name of the platform for which the crawler should run.
        region (str): The geographical region targeted by the crawler.
        con_threads (int): The number of concurrent threads the crawler will run.
        crawler_type (str): The type of crawler to execute (e.g., "data", "log").
        max_retries (int): Optional, specifies the maximum number of retry attempts.
            Defaults to 3.

    Raises:
        subprocess.CalledProcessError: If the subprocess fails and all retry attempts
            are exhausted.
    """
    original_cwd = os.getcwd()
    crawler_path = f"crawlers/{platform}/{crawler_type}.py"
    
    for attempt in range(max_retries):
        try:
            os.chdir(os.path.dirname(crawler_path))
            command = [
                "python",
                os.path.basename(crawler_path),
                "--platform", platform,
                "--region", region,
                "--con_threads", str(con_threads),
            ]
            result = subprocess.run(command, check=True)
            break  # Exit the loop if the crawler runs successfully
        except subprocess.CalledProcessError as e:
            logger.debug(f"Attempt {attempt + 1} failed: Error running {crawler_type} crawler for {platform} in {region}: {e}")
            if attempt < max_retries - 1:
                logger.info(f"Retrying in {2 ** attempt} seconds...")
                time.sleep(2 ** attempt)  # Exponential backoff
            else:
                logger.warning(f"Max retries exceeded for {crawler_type} crawler for {platform} in {region}.")
        finally:
            os.chdir(original_cwd)
def main():
    """
    Main script entry point for running different crawlers.

    This script accepts two command-line arguments, `platform` and `region`,
    to specify the platform and region for the crawlers. It runs both the
    listing crawler and PDP crawler for the given platform and region.

    Arguments:
        sys.argv[1] (str): The platform for which the crawlers are to be run.
        sys.argv[2] (str): The region for which the crawlers are to be run.

    Behavior:
        The script prints the purpose and details of the processes being
        executed, and runs two types of crawlers sequentially: the listing
        crawler and the PDP crawler.

    Usage:
        Requires exactly two arguments: the platform and region. Prints a
        usage message and exits if the provided arguments are incorrect.

    Raises:
        SystemExit: If the incorrect number of command-line arguments is
        provided.
    """
    if len(sys.argv) != 4:
        print("Usage: python run.py <platform> <region> <concurrent_threads>")
        sys.exit(1)

    # print(sys.argv)

    platform = sys.argv[1]
    region = str(sys.argv[2]).lower()
    try:
        con_threads = int(sys.argv[3])
    except:
        con_threads=5
    crawler_path = f"crawlers/{platform}"
    logger = ScrapperLogger(script_name=platform, region=region,crawler_path=crawler_path)
    # Run the listing crawler
    logger.info(f"Initiating product listing crawl for brand '{platform}' in the {region}")
    run_crawler(platform, region, "listing",logger,con_threads)
    # Run the PDP crawler
    logger.info(f"Initiating Product Detail Page (PDP) crawler for '{platform}' in the '{region}' region")
    run_crawler(platform, region, "pdp",logger,con_threads)
#
if __name__ == "__main__":
    main()
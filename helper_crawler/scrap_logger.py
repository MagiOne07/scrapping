import os
import traceback
import logging
import sys
from datetime import datetime
import pytz
from typing import Any, Dict, Optional
import logging.handlers
# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from helper_crawler.json_encoder import json_serialize

"""Logger class implemented to log locally instead of sending to Loki"""
class ScrapperLogger:
    def __init__(self, script_name: str, region: str,crawler_path:str=None):
        self.script_name = script_name
        self.region = region
        # Create logs directory if it doesn't exist
        if crawler_path is None:
            self.logs_dir = os.path.join(os.getcwd(), "logs")
        else:
            self.logs_dir = os.path.join(crawler_path, "logs")
        if not os.path.exists(self.logs_dir):
            os.makedirs(self.logs_dir)
        self.date_str = datetime.now().strftime("%Y%m%d")
        self.log_file = os.path.join(self.logs_dir, f"{script_name}_{region}_{self.date_str}.log")
        self.logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        """Setup a local file logger with rotating file handler"""
        logger = logging.getLogger(f"scrap-{self.script_name}-{self.region}")
        
        # Clear any existing handlers to avoid duplicates
        if logger.handlers:
            logger.handlers.clear()
        
        # Create a formatter
        formatter = logging.Formatter('%(message)s')
        
        # Create a rotating file handler (10MB max size, keep 5 backup files)
        file_handler = logging.handlers.RotatingFileHandler(
            self.log_file,
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        file_handler.setFormatter(formatter)
        
        # Add console handler for immediate feedback
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        
        # Add handlers to logger
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        logger.setLevel(logging.INFO)
        
        return logger

    def _get_ist_time(self) -> str:
        """Get current time in IST format"""
        ist = pytz.timezone('Asia/Kolkata')
        return datetime.now(ist).strftime('%Y-%m-%d %H:%M:%S %Z')

    def _format_log(self, level: str, message: str, extra_fields: Dict = None) -> str:
        """Format log message with additional context"""
        log_data = {
            "timestamp": self._get_ist_time(),
            "script_name": self.script_name,
            "region": self.region,
            "level": level,
            "message": message,
            "current_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        if extra_fields:
            log_data.update(extra_fields)
        # Use the custom JSON serializer instead of json.dumps
        return json_serialize(log_data)

    def info(self, message: str, **kwargs):
        """Log info level message with optional extra fields"""
        self.logger.info(self._format_log("INFO", message, kwargs))

    def warning(self, message: str, **kwargs):
        """Log warning level message with optional extra fields"""
        self.logger.warning(self._format_log("WARNING", message, kwargs))

    def error(self, message: str, **kwargs):
        """Log error level message with optional extra fields"""
        exc_type, exc_value, exc_traceback = sys.exc_info()
        
        extra_fields = {
            "error_type": exc_type.__name__ if exc_type else None,
            "error_details": str(exc_value) if exc_value else None,
            "stack_trace": traceback.format_exc() if exc_value else None
        }
        extra_fields.update(kwargs)
        
        self.logger.error(self._format_log("ERROR", message, extra_fields))

    def debug(self, message: str, **kwargs):
        """Log debug level message with optional some extra fields"""
        self.logger.debug(self._format_log("DEBUG", message, kwargs)) 
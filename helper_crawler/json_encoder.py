import json
from datetime import datetime, date
class CustomJSONEncoder(json.JSONEncoder):
    """
    Custom JSON encoder that handles datetime and date objects by converting them to ISO format strings.
    """
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return super().default(obj)

def json_serialize(obj):
    """
    Helper function to serialize objects to JSON string using the custom encoder.
    
    Args:
        obj: The object to serialize to JSON
        
    Returns:
        A JSON-formatted string
    """
    return json.dumps(obj, cls=CustomJSONEncoder) 
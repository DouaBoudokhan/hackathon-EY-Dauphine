"""
Car identification using GPT-4o Vision
"""
import os
import json
import base64
import logging
from typing import Dict, Any, Optional

from openai import AzureOpenAI

from src.config import AZURE_OPENAI_ENDPOINT1, AZURE_OPENAI_DEPLOYMENT1, AZURE_OPENAI_KEY1

logger = logging.getLogger(__name__)


def identify_car_make_model(img_path: str, api_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Use Azure OpenAI GPT-4o Vision to identify car make, model, and year.
    
    Args:
        img_path: Path to the car image
        api_key: Azure OpenAI API key (from environment if not provided)
        
    Returns:
        Dictionary with make, model, year, and confidence
    """
    try:
        if api_key is None:
            api_key = AZURE_OPENAI_KEY1
            if not api_key:
                logger.warning("AZURE_OPENAI_KEY not set, skipping car identification")
                return {'make': 'Unknown', 'model': 'Unknown', 'year': 'Unknown', 'error': 'API key not found'}
        
        client = AzureOpenAI(
            api_key=api_key,
            api_version="2024-02-15-preview",
            azure_endpoint=AZURE_OPENAI_ENDPOINT1
        )
        
        with open(img_path, 'rb') as image_file:
            image_data = base64.b64encode(image_file.read()).decode('utf-8')
        
        ext = os.path.splitext(img_path)[1].lower()
        mime_type = 'image/jpeg' if ext in ['.jpg', '.jpeg'] else f'image/{ext[1:]}'
        
        prompt = """Analyze this image and identify the car's make, model, and year.
        
Please respond in this exact JSON format:
{
    "make": "car manufacturer (e.g., Toyota, BMW, Ford)",
    "model": "specific model (e.g., Camry, 3 Series, Mustang)",
    "year": "year or year range (e.g., 2018, 2015-2018)",
    "confidence": "high/medium/low"
}

Only respond with the JSON, no additional text."""
        
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT1,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{image_data}"
                            }
                        }
                    ]
                }
            ],
            max_completion_tokens=300
        )
        
        result_text = response.choices[0].message.content.strip()
        
        if '```json' in result_text:
            result_text = result_text.split('```json')[1].split('```')[0].strip()
        elif '```' in result_text:
            result_text = result_text.split('```')[1].split('```')[0].strip()
        
        result = json.loads(result_text)
        logger.info(f"Car identified: {result.get('make')} {result.get('model')} {result.get('year')}")
        
        return result
        
    except Exception as e:
        logger.error(f"Error identifying car: {str(e)}")
        return {
            'make': 'Unknown',
            'model': 'Unknown',
            'year': 'Unknown',
            'error': str(e)
        }

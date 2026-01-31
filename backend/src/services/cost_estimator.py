"""
Repair cost estimation using GPT-4o for Tunisian market
"""
import re
import json
import logging
from typing import Dict, Any, List, Optional

from openai import AzureOpenAI

from src.config import AZURE_OPENAI_ENDPOINT1, AZURE_OPENAI_DEPLOYMENT1, AZURE_OPENAI_KEY1

logger = logging.getLogger(__name__)


def estimate_repair_costs(
    car_info: Dict[str, Any],
    damage_mappings: List[Dict],
    damages_detected: List[Dict],
    user_description: Optional[str] = None,
    user_declared_cost: Optional[float] = None,
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    Use Azure OpenAI GPT-4o to estimate repair costs in Tunisian Dinar (TND).
    Designed for insurance companies in Tunisia.
    
    Args:
        car_info: Dictionary with car make, model, year
        damage_mappings: List of damage-to-part mappings
        damages_detected: List of detected damages with details
        user_description: Optional user-provided description of the damage/accident
        user_declared_cost: Optional user-declared repair cost for fraud comparison
        api_key: Azure OpenAI API key
        
    Returns:
        Dictionary with detailed cost estimates and recommendations
    """
    try:
        if api_key is None:
            api_key = AZURE_OPENAI_KEY1
            if not api_key:
                logger.warning("AZURE_OPENAI_KEY1 not set, skipping cost estimation")
                return {'error': 'API key not found'}
        
        client = AzureOpenAI(
            api_key=api_key,
            api_version="2024-02-15-preview",
            azure_endpoint=AZURE_OPENAI_ENDPOINT1
        )
        
        damage_summary = []
        for mapping in damage_mappings:
            damage_summary.append({
                'damage_type': mapping['damage_type'],
                'affected_part': mapping['part_name'],
                'severity_score': mapping.get('damage_area_percentage', 0)
            })
        
        damages_text = "\n".join([f"- {d['damage_type']} on {d['affected_part']} (severity: {d['severity_score']:.2f}%)" for d in damage_summary])
        
        # Build user input section for fraud analysis
        user_input_section = ""
        if user_description or user_declared_cost:
            user_input_section = "\n\nUSER DECLARED INFORMATION (COMPARE WITH AI DETECTION FOR FRAUD):"
            if user_description:
                user_input_section += f"\nUser's damage description: \"{user_description}\""
            if user_declared_cost:
                user_input_section += f"\nUser's declared repair cost: {user_declared_cost} TND"
            user_input_section += "\n\nIMPORTANT: Compare the user's description and declared cost with your AI assessment. Flag any significant discrepancies as potential fraud indicators."
        
        prompt = f"""You are an AI damage assessor for Tunisian insurance companies. Your purpose is to OPTIMIZE EXPERT TIME by providing automated damage assessment and DETECT POTENTIAL FRAUD.

VEHICLE: {car_info.get('make', 'Unknown')} {car_info.get('model', 'Unknown')} ({car_info.get('year', 'Unknown')})


{user_input_section}

TASK: Provide detailed repair cost estimates in Tunisian Dinar (TND) to help insurance experts quickly validate claims.

Tunisian Market Rates:
- Labor: 30-80 TND/hour
- Currency conversion: 1 USD ≈ 3.1 TND, 1 EUR ≈ 3.4 TND  
- Import duties: 20-30% on parts

FRAUD DETECTION: Flag any inconsistencies:
- Excessive damage claims vs. visible damage
- High-value parts claimed on low-value vehicles
- Damage patterns inconsistent with reported accident
- Previous damage being claimed as new
- Discrepancy between user declared cost and AI estimate (if provided)
- Discrepancy between user description and detected damages (if provided)

Respond with ONLY valid JSON (no comments, no trailing commas):
{{"vehicle_summary":{{"make":"string","model":"string","year":"string","market_value_tnd":"range in TND"}},"damage_assessments":[{{"damage_type":"string","affected_part":"string","recommendation":"REPAIR or REPLACE","estimated_cost_tnd":0,"notes":"string"}}],"cost_summary":{{"total_parts_cost_tnd":0,"total_labor_cost_tnd":0,"subtotal_tnd":0,"contingency_10_percent":0,"total_estimated_cost_tnd":0,"cost_range_min_tnd":0,"cost_range_max_tnd":0}},"insurance_recommendation":{{"claim_validity":"VALID/QUESTIONABLE","total_loss_assessment":"string","recommended_action":"APPROVE_REPAIR/TOTAL_LOSS/INVESTIGATE","fraud_indicators":[],"notes":"string for insurance expert"}},"tunisian_market_notes":{{"parts_availability":"string","recommended_garages":"string","estimated_repair_time_days":0,"additional_considerations":"string"}}}}"""

        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT1,
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI assistant for Tunisian insurance companies. Your primary goal: OPTIMIZE EXPERT TIME through automated assessment. Your secondary goal: DETECT FRAUD. Respond ONLY with valid JSON. All prices in TND (Tunisian Dinar)."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_completion_tokens=2000,
            response_format={"type": "json_object"}
        )
        
        result_text = response.choices[0].message.content.strip()
        
        if '```json' in result_text:
            result_text = result_text.split('```json')[1].split('```')[0].strip()
        elif '```' in result_text:
            result_text = result_text.split('```')[1].split('```')[0].strip()
        
        result_text = result_text.replace('\n', ' ').replace('\r', ' ')
        result_text = re.sub(r',\s*}', '}', result_text)
        result_text = re.sub(r',\s*]', ']', result_text)
        
        try:
            result = json.loads(result_text)
        except json.JSONDecodeError:
            match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if match:
                result = json.loads(match.group())
            else:
                raise
        
        logger.info(f"Cost estimation completed. Total: {result.get('cost_summary', {}).get('total_estimated_cost_tnd', 'N/A')} TND")
        
        return result
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing cost estimation response: {str(e)}")
        return {
            'error': f'Failed to parse response: {str(e)}',
            'raw_response': result_text if 'result_text' in locals() else 'No response'
        }
    except Exception as e:
        logger.error(f"Error estimating repair costs: {str(e)}")
        return {'error': str(e)}

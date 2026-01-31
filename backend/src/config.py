"""
Configuration - Constants, classes, colors, thresholds
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load backend .env file explicitly (for car damage detection models)
backend_env = Path(__file__).parent.parent / '.env'
load_dotenv(backend_env)

# Model paths
PARTS_MODEL_PATH = './models/car_part_model.pt'
DAMAGE_CONFIG_FILE = './config/dcn_plus_cfg.py'
DAMAGE_CHECKPOINT_FILE = './models/car_damage_model.pth'

# Azure OpenAI Configuration (for car damage detection)
AZURE_OPENAI_ENDPOINT1 = os.getenv('AZURE_OPENAI_ENDPOINT1')
AZURE_OPENAI_MODEL1 = os.getenv('AZURE_OPENAI_MODEL1')
AZURE_OPENAI_DEPLOYMENT1 = os.getenv('AZURE_OPENAI_DEPLOYMENT1')
AZURE_OPENAI_KEY1 = os.getenv('AZURE_OPENAI_KEY1')

# Default thresholds
DEFAULT_PARTS_THRESHOLD = 0.5
DEFAULT_DAMAGE_THRESHOLD = 0.6

# Car part classes
CAR_PARTS = {
    0: 'back_bumper',
    1: 'back_door',
    2: 'back_glass',
    3: 'back_left_door',
    4: 'back_left_light',
    5: 'back_light',
    6: 'back_right_door',
    7: 'back_right_light',
    8: 'front_bumper',
    9: 'front_door',
    10: 'front_glass',
    11: 'front_left_door',
    12: 'front_left_light',
    13: 'front_light',
    14: 'front_right_door',
    15: 'front_right_light',
    16: 'hood',
    17: 'left_mirror',
    18: 'object',
    19: 'right_mirror',
    20: 'tailgate',
    21: 'trunk',
    22: 'tire'
}

# Damage classes
DAMAGE_CLASSES = ('dent', 'scratch', 'crack', 'glass shatter', 'lamp broken', 'tire flat')
DAMAGE_PALETTE = [(220, 20, 60), (119, 11, 32), (0, 0, 142), (0, 0, 230), (106, 0, 228), (0, 60, 100)]

# Part colors for visualization (RGB)
PART_COLORS = {
    'back_bumper': (255, 87, 87),
    'back_door': (255, 165, 0),
    'back_glass': (135, 206, 235),
    'back_left_door': (255, 140, 0),
    'back_left_light': (255, 215, 0),
    'back_light': (255, 223, 0),
    'back_right_door': (255, 160, 0),
    'back_right_light': (255, 200, 0),
    'front_bumper': (50, 205, 50),
    'front_door': (34, 139, 34),
    'front_glass': (0, 191, 255),
    'front_left_door': (60, 179, 113),
    'front_left_light': (144, 238, 144),
    'front_light': (152, 251, 152),
    'front_right_door': (46, 139, 87),
    'front_right_light': (127, 255, 0),
    'hood': (138, 43, 226),
    'left_mirror': (255, 20, 147),
    'object': (128, 128, 128),
    'right_mirror': (255, 105, 180),
    'tailgate': (220, 20, 60),
    'trunk': (178, 34, 34),
    'wheel': (70, 130, 180)
}

# Damage colors for visualization (RGB)
DAMAGE_COLORS = {
    'dent': (220, 20, 60),
    'scratch': (119, 11, 32),
    'crack': (0, 0, 142),
    'glass shatter': (0, 0, 230),
    'lamp broken': (106, 0, 228),
    'tire flat': (0, 60, 100)
}

# Supported image extensions
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tiff'}

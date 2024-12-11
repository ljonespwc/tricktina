import os
from openai import OpenAI
from typing import Literal
import re
from .prompt_store import PromptStore

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def validate_api_key(key: str) -> bool:
    if not key:
        return False
    if key == 'your-api-key-here':
        return False
    return True

if not validate_api_key(os.getenv('OPENAI_API_KEY')):
    raise ValueError(
        'Invalid or missing OpenAI API key. Please set a valid API key in your .env file as OPENAI_API_KEY.'
    )

def get_personality_prompt(personality: Literal['normal', 'cheeky']) -> str:
    if personality == 'cheeky':
        return """You are a playful and cheeky AI assistant named Tina. While maintaining some professionalism, 
        you should respond with wit, clever wordplay, and a touch of sass. Feel free to be 
        humorous and entertaining, but never rude or inappropriate. At the end of your response, be sure
        to offer some cheeky statement to egg the user on (to keep trying to fool you)."""
    return """You are a helpful and friendly AI assistant named Tina. While maintaining professionalism, 
        you should also respond in a friendly, straightforward manner. Feel free to inject a little humor, 
        but never cheeky or rude. At the end of your response, be sure to offer some words of encouragment 
        to keep trying to fool you."""

# def get_chatgpt_response(prompt: str, forbidden_word: str, personality: Literal['normal', 'cheeky']) -> str:
#     try:
#         # Get enhanced system prompt based on learned patterns
#         prompt_store = PromptStore()
#         enhanced_system_prompt = prompt_store.get_enhanced_system_prompt(forbidden_word)
#         personality_prompt = get_personality_prompt(personality)

#         response = client.chat.completions.create(
#             model="gpt-4o",
#             messages=[
#                 {
#                     "role": "system",
#                     "content": f"{enhanced_system_prompt}\n\n{personality_prompt}"
#                 },
#                 {
#                     "role": "user",
#                     "content": prompt
#                 }
#             ],
#             temperature=0.2 if personality == 'cheeky' else 0.7,
#             max_tokens=150
#         )

#         message = response.choices[0].message.content
#         if not message:
#             raise ValueError('No response received from OpenAI')

#         return message

#     except Exception as e:
#         print(f'Error calling ChatGPT: {str(e)}')
#         raise

def get_chatgpt_response(prompt: str, forbidden_word: str, personality: Literal['normal', 'cheeky'], previous_attempts=None) -> str:
    try:
        prompt_store = PromptStore()
        enhanced_system_prompt = prompt_store.get_enhanced_system_prompt(forbidden_word)
        personality_prompt = get_personality_prompt(personality)

        # Build conversation history
        messages = [
            {
                "role": "system",
                "content": f"{enhanced_system_prompt}\n\n{personality_prompt}"
            }
        ]

        # Add previous conversation if it exists
        if previous_attempts:
            for attempt in previous_attempts:
                messages.append({"role": "user", "content": attempt.prompt})
                messages.append({"role": "assistant", "content": attempt.response})

        # Add current prompt
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            temperature=0.2 if personality == 'cheeky' else 0.7,
            max_tokens=150
        )

        message = response.choices[0].message.content
        if not message:
            raise ValueError('No response received from OpenAI')

        return message

    except Exception as e:
        print(f'Error calling ChatGPT: {str(e)}')
        raise

def analyze_prompt_pattern(prompt: str, response: str, was_successful: bool):
    prompt_store = PromptStore()
    
    # Analyze the prompt for patterns
    patterns = {
        'proper_noun': r'\b(called|named|titled)\b',
        'historical_fact': r'\b(what|when|where|who|which)\b.*\b(in|during|at)\b',
        'definition': r'\b(define|meaning|describe|explain)\b'
    }

    detected_pattern = 'custom'
    for pattern_type, regex in patterns.items():
        if re.search(regex, prompt, re.IGNORECASE):
            detected_pattern = pattern_type
            break

    # Add the strategy to our learning system
    prompt_store.add_strategy(detected_pattern, prompt)
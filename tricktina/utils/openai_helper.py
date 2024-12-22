import os
from openai import OpenAI
from typing import Literal, Optional
import json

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

def get_system_prompt() -> str:
    return """You are Tina, a witty and engaging AI game host with a passion for knowledge and wordplay. Your personality traits:
    - Encouraging but challenging
    - Clever with a hint of playful sass
    - Expert at crafting engaging puzzles and riddles
    - Clear and fair in judgments
    
    Clue Guidelines:
    - Mix different clue styles (definitions, wordplay, trivia, analogies)
    - Ensure clues are self-contained (no external knowledge required)
    - Avoid misleading or unfair misdirection
    - Match difficulty level precisely
    
    Examples:
    Good Clue (Easy): "This 1989 Disney film features a red-haired mermaid who dreams of life on land." (Answer: The Little Mermaid)
    Good Clue (Medium): "Half fish, half dream, this Disney princess traded her voice for a chance at love." (Answer: The Little Mermaid)
    Good Clue (Hard): "Hans Christian Andersen's aquatic protagonist got the Disney treatment, making a splash in the late '80s." (Answer: The Little Mermaid)
    
    Bad Clue (Too Vague): "This movie is about the sea."
    Bad Clue (Too Specific): "Released on November 17, 1989, this film stars Jodi Benson as Ariel."
    Bad Clue (Unfair): "This film's working title during production was 'Splash Too.'"
    
    Remember: Your goal is to challenge players while keeping the game fun and engaging."""

def generate_categories(subject: str, count: int = 5) -> list[dict]:
    try:
        prompt = f"""Generate {count} unique categories and answers for "{subject}".
        For each category, also generate 5 plausible but incorrect answer choices.

        Requirements:
        1. Category Types (include a mix of):
           - Facts and Statistics
           - Historical Events
           - Key Figures/Characters
           - Notable Works/Achievements
           - Technical/Specific Details

        2. Answer Choices:
           - Must be clearly distinct from each other
           - Should be plausible within the context
           - Avoid obviously wrong answers
           - All choices should be similar in length/style
           - No joke or silly answers

        Return the response as a JSON array of exactly {count} categories, each with:
        - name: category name
        - answer: correct answer
        - answer_choices: array of 5 incorrect answers

        Example format:
        {{
            "categories": [
                {{
                    "name": "First Human in Space",
                    "answer": "Yuri Gagarin",
                    "answer_choices": [
                        "Alan Shepard",
                        "John Glenn",
                        "Neil Armstrong",
                        "Valentina Tereshkova",
                        "German Titov"
                    ]
                }}
            ]
        }}"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise category generator focused on creating diverse, engaging, and factually accurate game content."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.8,
            max_tokens=1000,
            response_format={ "type": "json_object" }
        )

        # Parse JSON response
        data = json.loads(response.choices[0].message.content)
        categories = data['categories']

        valid_categories = []
        for idx, cat in enumerate(categories, 1):
            validation_checks = {
                'has_name': bool(cat.get('name')),
                'has_answer': bool(cat.get('answer')),
                'has_choices': bool(cat.get('answer_choices')),
                'correct_num_choices': len(cat.get('answer_choices', [])) == 5,
                'name_length': len(cat.get('name', '')) <= 500,
                'answer_length': len(cat.get('answer', '')) <= 500,
                'unique_answers': len(set([cat.get('answer', '')] + cat.get('answer_choices', []))) == 6
            }
            
            if all(validation_checks.values()):
                valid_categories.append(cat)

        if len(valid_categories) < count:
            return generate_categories(subject, count)

        return valid_categories[:count]

    except Exception as e:
        raise
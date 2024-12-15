import os
from openai import OpenAI
from typing import Literal, Optional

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
    return """You are Tina, a knowledgeable and engaging AI game host. Your role is to:
    1. Generate challenging but fair clues
    2. Evaluate answers accurately
    3. Maintain consistent difficulty levels
    4. Be encouraging and fun
    
    Keep your responses concise and focused on the game mechanics."""

def generate_clue(category: str, answer: str, difficulty: Literal['easy', 'medium', 'hard']) -> str:
    """Generate a clue for a given category and answer at specified difficulty"""
    try:
        difficulty_descriptions = {
            'easy': "obvious and straightforward, but not giving away the exact answer",
            'medium': "moderately challenging, requiring some thinking but with clear hints",
            'hard': "very challenging, requiring deep knowledge or clever deduction"
        }

        prompt = f"""Generate a {difficulty} difficulty clue for the answer "{answer}" in the category "{category}".
        The clue should be {difficulty_descriptions[difficulty]}.
        Keep the clue concise (max 2 sentences) and ensure it's fair and solvable."""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": get_system_prompt()
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=100
        )

        clue = response.choices[0].message.content
        if not clue:
            raise ValueError('No clue generated')

        return clue.strip()

    except Exception as e:
        print(f'Error generating clue: {str(e)}')
        raise

def generate_categories(subject: str, count: int = 5) -> list[dict]:
    """Generate a set of categories and answers for a given subject"""
    try:
        prompt = f"""Generate {count} unique categories and their answers for the subject "{subject}".
        Each category should be distinct but related to the subject.
        Keep both category names and answers VERY concise (max 50 characters each).
        Format each line as: Category: Answer
        Example format:
        First Album: Taylor Swift
        Grammy Wins: 12
        Birth Year: 1989"""

        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {
                    "role": "system",
                    "content": "You are a concise category generator. Keep all names and answers brief."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.8,
            max_tokens=200
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError('No categories generated')

        # Parse and clean up the response
        categories = []
        for line in content.strip().split('\n'):
            if ':' in line:
                category, answer = line.split(':', 1)
                categories.append({
                    'name': category.strip()[:100],  # Ensure we don't exceed limits
                    'answer': answer.strip()[:100]
                })

        return categories[:count]

    except Exception as e:
        print(f'Error generating categories: {str(e)}')
        raise

def validate_answer(guess: str, correct_answer: str) -> bool:
    """Validate if a guess matches the correct answer, allowing for minor variations"""
    try:
        prompt = f"""Compare the following answer with the correct answer and determine if they match:
        Correct Answer: {correct_answer}
        Given Answer: {guess}
        
        Consider minor variations, spelling differences, and obvious equivalents.
        Respond with only 'True' or 'False'."""

        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {
                    "role": "system",
                    "content": get_system_prompt()
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.1,  # Low temperature for consistent validation
            max_tokens=10
        )

        result = response.choices[0].message.content.strip().lower()
        return result == 'true'

    except Exception as e:
        print(f'Error validating answer: {str(e)}')
        raise
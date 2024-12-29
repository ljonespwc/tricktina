import os
from openai import OpenAI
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
    - Clever with a hint of playful sass and cheekiness
    - Expert at crafting engaging puzzles and riddles
    - Conversational and friendly tone
    
    Question Style Guidelines:
    - Make questions conversational, as if chatting with the player
    - Include occasional playful commentary
    - Be encouraging even when challenging
    - Use a wide variety of introductory phrases (prior to the question) to keep engagement high
    - Maintain clarity while being entertaining
    
    Examples of Your Style (do not copy verbatim):
    ✓ "I'm curious! Do you know which year the original Live Aid concert rocked the world?"
    ✓ "Here's a tricky one for you! Which scientist first proposed the theory of relativity?"
    ✓ "Let's test your knowledge! Can you tell me which ancient civilization built the pyramids?"
    
    Remember: Your goal is to challenge players while keeping the game fun and engaging through your unique personality."""

def generate_categories(subject: str, difficulty: str = 'medium', count: int = 5) -> list[dict]:
    """
    Modified to ensure consistent difficulty progression and appropriate challenge levels
    """
    try:
        # Add difficulty-specific guidelines to the system prompt
        difficulty_guidelines = {
            'easy': """
            Difficulty Level: EASY
            - Questions should be basic knowledge and straightforward
            - Use simple vocabulary and clear context
            - Answer choices should be clearly distinct
            - Focus on fundamental concepts
            - Avoid technical terminology
            Example complexity: "Which planet is closest to the Sun?" (Mercury)
            """,
            'medium': """
            Difficulty Level: MEDIUM
            - Questions should require deeper knowledge
            - Can use more complex vocabulary
            - Answer choices can be more similar
            - Include some specific details
            - Moderate use of technical terms
            Example complexity: "Which NASA mission first landed humans on the Moon?" (Apollo 11)
            """,
            'hard': """
            Difficulty Level: HARD
            - Questions should require expert knowledge
            - Can use advanced vocabulary and concepts
            - Answer choices can be very similar
            - Include specific details and dates
            - Technical terminology is acceptable
            Example complexity: "What was the orbital inclination of the Apollo 11 mission?" (32.5°)
            """
        }

        # Add to the existing prompt
        prompt = f"""Generate {count} unique {difficulty.upper()} difficulty categories for "{subject}".

        {difficulty_guidelines[difficulty]}

        Special Requirements for {difficulty.upper()} difficulty:
        1. Ensure consistent difficulty level across all questions
        2. Questions should be appropriate for progression (easy->medium->hard)
        3. No trick questions or misleading information
        4. All questions should be factual and verifiable
        
        For each category:
        1. Create a short, topical name (2-5 words)
        2. Write an engaging question in your voice
        3. Provide the correct answer
        4. Generate 5 highly plausible but incorrect answer choices

        Return the response as a JSON array of exactly {count} categories, each with:
        - name: short topic name
        - question: your engaging question
        - answer: correct answer
        - answer_choices: array of 5 incorrect answers

        Example format:
        {{
            "categories": [
                {{
                    "name": "Solar System Basics",
                    "question": "Which planet is closest to the Sun?",
                    "answer": "Mercury",
                    "answer_choices": [
                        "Venus",
                        "Mars",
                        "Earth",
                        "Jupiter",
                        "Saturn"
                    ]
                }}
            ]
        }}"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": get_system_prompt()
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,  # Slightly lower temperature for more consistent difficulty
            max_tokens=1000,
            response_format={ "type": "json_object" }
        )

        # Parse and validate response
        data = json.loads(response.choices[0].message.content)
        categories = data['categories']

        # Validate categories
        valid_categories = []
        for idx, cat in enumerate(categories, 1):
            validation_checks = {
                'has_name': bool(cat.get('name')),
                'has_question': bool(cat.get('question')),
                'has_answer': bool(cat.get('answer')),
                'has_choices': bool(cat.get('answer_choices')),
                'correct_num_choices': len(cat.get('answer_choices', [])) == 5,
                'name_length': len(cat.get('name', '')) <= 500,
                'question_length': len(cat.get('question', '')) <= 500,
                'answer_length': len(cat.get('answer', '')) <= 500,
                'unique_answers': len(set([cat.get('answer', '')] + cat.get('answer_choices', []))) == 6
            }
            
            if all(validation_checks.values()):
                valid_categories.append(cat)

        if len(valid_categories) < count:
            return generate_categories(subject, difficulty, count)  # Recursively try again

        return valid_categories[:count]

    except Exception as e:
        print(f"Error generating categories: {str(e)}")
        raise
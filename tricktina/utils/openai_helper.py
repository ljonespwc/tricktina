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
    try:
        system_prompt = get_system_prompt()
        
        # Add difficulty-specific guidelines
        difficulty_guidelines = {
            'easy': """
            Difficulty Level: EASY
            - Category Names: Use clear, straightforward topics
            - Questions: Use simple language and provide clear context
            - Answer Choices: Make alternatives distinctly different
            - Knowledge Level: Focus on common knowledge and basic facts
            Example: "First iPod" with question "Hey there! Can you tell me which year Apple released their very first iPod?"
            """,
            'medium': """
            Difficulty Level: MEDIUM
            - Category Names: Use more specific topics
            - Questions: Include more detailed context
            - Answer Choices: Use closer alternatives that require careful thought
            - Knowledge Level: Include moderate details and specific information
            Example: "iPod Interface" with question "Here's a tricky one! Which iPod model first introduced the famous click wheel design?"
            """,
            'hard': """
            Difficulty Level: HARD
            - Category Names: Use technical or specialized topics
            - Questions: Include complex context and specific details
            - Answer Choices: Use very similar alternatives that require expert knowledge
            - Knowledge Level: Focus on deep knowledge and technical details
            Example: "iPod Hardware" with question "Tech wizards, listen up! What was the groundbreaking storage technology used in the third-generation iPod Mini?"
            """
        }

        prompt = f"""Generate {count} unique {difficulty.upper()} difficulty categories for "{subject}".

        {difficulty_guidelines[difficulty]}

        For each category:
        1. Create a short, topical name (2-5 words)
        2. Write an engaging question in your voice
        3. Provide the correct answer
        4. Generate 5 highly plausible but incorrect answer choices

        Requirements:
        1. Category Names Should Be:
           - Brief and topic-focused
           - Never give away the answer
           - No question marks or full questions
           Example: "Live Aid" (not "Live Aid Concert Year")

        2. Questions Should Be:
           - Written in your unique voice and style
           - Clear and specific
           - Include any necessary context
           - Use varied introductory phrases
           Example: "I'm curious! Do you know which year the original Live Aid concert rocked the world?"

        3. Answer Choices:
           - Must be clearly distinct from each other
           - Should be plausible within the context
           - Avoid obviously wrong answers
           - All choices should be similar in length/style
           - No joke or silly answers
           - Difficulty of choices should match {difficulty.upper()} level

        Return the response as a JSON array of exactly {count} categories, each with:
        - name: short topic name
        - question: your engaging question
        - answer: correct answer
        - answer_choices: array of 5 incorrect answers

        Example format:
        {{
            "categories": [
                {{
                    "name": "Live Aid",
                    "question": "I'm curious! Do you know which year the original Live Aid concert rocked the world?",
                    "answer": "1985",
                    "answer_choices": [
                        "1984",
                        "1983",
                        "1986",
                        "1987",
                        "1988"
                    ]
                }}
            ]
        }}"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.9,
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
            return generate_categories(subject, count)

        return valid_categories[:count]

    except Exception as e:
        raise
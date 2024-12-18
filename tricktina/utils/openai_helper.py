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

def generate_clue(category: str, answer: str, difficulty: Literal['easy', 'medium', 'hard']) -> str:
    try:
        difficulty_level = int(difficulty)
        
        # Define difficulty characteristics
        difficulty_map = {
            'style': (
                "straightforward and descriptive" if difficulty_level <= 3
                else "clever and somewhat indirect" if difficulty_level <= 7
                else "cryptic and challenging"
            ),
            'elements': (
                "obvious features and common knowledge" if difficulty_level <= 3
                else "moderate knowledge and some wordplay" if difficulty_level <= 7
                else "deep knowledge and complex wordplay"
            ),
            'approach': (
                "direct hints" if difficulty_level <= 3
                else "partial hints and clever references" if difficulty_level <= 7
                else "subtle references and intricate connections"
            )
        }

        prompt = f"""Generate a level {difficulty_level}/10 clue for "{answer}" in category "{category}".

        Clue Requirements:
        - Style: {difficulty_map['style']}
        - Use: {difficulty_map['elements']}
        - Approach: {difficulty_map['approach']}
        - Length: One or two sentences maximum
        - Must be fair and solvable
        
        Category Context: Consider how "{category}" relates to the answer when crafting the clue.
        
        Additional Guidelines:
        - For numbers/dates: Use creative ways to reference them
        - For names: Focus on notable achievements or characteristics
        - For places: Reference unique features or historical significance
        - For concepts: Use analogies or related examples
        
        Avoid:
        - Direct definitions for hard difficulties
        - Obscure references
        - Misleading information"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=100
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print(f'Error generating clue: {str(e)}')
        raise

def generate_categories(subject: str, count: int = 5) -> list[dict]:
    try:
        prompt = f"""Generate {count} unique categories and answers for "{subject}".

        Requirements:
        1. Category Types (include a mix of):
           - Facts and Statistics
           - Historical Events
           - Key Figures/Characters
           - Notable Works/Achievements
           - Technical/Specific Details

        2. Difficulty Distribution:
           - 1-2 Easy categories (common knowledge)
           - 2-3 Medium categories (moderate knowledge)
           - 1 Hard category (deeper knowledge)

        3. Format Rules:
           - Category names: Clear but intriguing, max 50 chars
           - Answers: Specific and verifiable, max 50 chars
           - Include mix of numerical and text answers
           - DO NOT use numbers as prefixes

        4. Avoid:
           - Overlapping categories
           - Overly obscure information
           - Subjective answers
           - Temporary/changing answers

        Format each line exactly as: Category: Answer

        Example for "Space Exploration":
        First Human in Space: Yuri Gagarin
        Apollo Moon Landings: 6
        Mars Rover Name: Curiosity
        Space Station Letters: ISS
        Largest Planet: Jupiter"""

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
            max_tokens=200
        )

        # Enhanced parsing with validation
        categories = []
        seen_answers = set()
        
        for line in response.choices[0].message.content.strip().split('\n'):
            if ':' in line:
                category, answer = line.split(':', 1)
                category = category.strip()
                answer = answer.strip()
                
                # Validation checks
                if (
                    len(category) <= 50 and 
                    len(answer) <= 50 and 
                    answer not in seen_answers and
                    category not in [c['name'] for c in categories]
                ):
                    categories.append({
                        'name': category,
                        'answer': answer
                    })
                    seen_answers.add(answer)

        # If we don't have enough valid categories, generate more
        if len(categories) < count:
            return generate_categories(subject, count)  # Recursive call

        return categories[:count]

    except Exception as e:
        print(f'Error generating categories: {str(e)}')
        raise

def validate_answer(guess: str, correct_answer: str) -> bool:
    try:
        prompt = f"""Compare the following answer with the correct answer:
        Correct Answer: {correct_answer}
        Given Answer: {guess}

        Validation Rules:
        1. Basic Matching:
           - Case-insensitive comparison
           - Ignore extra spaces/punctuation
           - Allow minor spelling variations

        2. Number Handling:
           - Accept numerical equivalents (e.g., "12" = "twelve")
           - Allow common number formats (1M = 1 million)
           - Accept ranges if exact number is borderline

        3. Name Handling:
           - Accept common nicknames/variations
           - Allow reversed name order for people
           - Accept well-known abbreviations

        4. Special Cases:
           - Accept common alternative spellings
           - Allow generic terms for specific brands
           - Accept official alternative names

        Respond ONLY with 'True' or 'False'.
        When in doubt, be slightly generous but maintain game integrity."""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=10
        )

        result = response.choices[0].message.content.strip().lower()
        return result == 'true'

    except Exception as e:
        print(f'Error validating answer: {str(e)}')
        raise
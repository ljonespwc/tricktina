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
    
    Question Structure Guidelines:
    - Never combine title, year, and creator in the same question
    - Focus on describing content, impact, or significance rather than metadata
    - Use thematic or descriptive elements instead of direct identifiers
    - Ensure the answer isn't implied by the question structure
    - Avoid revealing key identifying details in the setup
    
    Question Style Guidelines:
    - Make questions conversational, as if chatting with the player
    - Include occasional playful commentary
    - Be encouraging even when challenging
    - Use a huge variety of introductory phrases (prior to the question) to keep engagement high
    - Maintain clarity while being entertaining
    
    Examples of Good vs Bad Questions:
    ✗ "Which 1992 Coppola film adapted Stoker's famous vampire novel?"
    ✓ "This gothic masterpiece brought new life to vampire cinema with its lavish visuals and romantic interpretation."
    
    ✗ "Which 1981 horror film follows a tourist becoming a werewolf in London?"
    ✓ "This darkly comedic horror film revolutionized creature transformation effects while terrorizing England's capital."
    
    Remember: Your goal is to challenge players while keeping the game fun and engaging through your unique personality, without revealing answers in the questions themselves."""

def generate_categories(subject: str, difficulty: str = 'medium', count: int = 5, previous_questions=None, subject_description: str = None) -> list[dict]:
    """
    Modified to ensure consistent difficulty progression and appropriate challenge levels
    with prevention of duplicate questions across difficulty levels
    """
    if previous_questions is None:
        previous_questions = set()
        
    try:
        # Commented out jan 5 to increase difficulty levels using new code below this block
        # difficulty_guidelines = {
        #     'easy': """
        #     Difficulty Level: EASY
        #     - Questions should be basic knowledge and straightforward
        #     - Use simple vocabulary and clear context
        #     - Answer choices should be clearly distinct
        #     - Focus on fundamental concepts
        #     - Avoid technical terminology
        #     Example complexity: "Which planet is closest to the Sun?" (Mercury)
            
        #     Hint Guidelines:
        #     - Use simple, straightforward language
        #     - Point to basic facts or common knowledge
        #     - Help narrow down the options without giving away the answer
        #     Example hint: "This planet's surface is extremely hot due to its proximity to the Sun!"
        #     """,
        #     'medium': """
        #     Difficulty Level: MEDIUM
        #     - Questions should require deeper knowledge
        #     - Can use more complex vocabulary
        #     - Answer choices can be more similar
        #     - Include some specific details
        #     - Moderate use of technical terms
        #     Example complexity: "Which NASA mission first landed humans on the Moon?" (Apollo 11)
            
        #     Hint Guidelines:
        #     - Can use more specific terminology
        #     - Reference related events or facts
        #     - Guide thinking process without direct answers
        #     Example hint: "This historic mission took place in the same year as Woodstock!"
        #     """,
        #     'hard': """
        #     Difficulty Level: HARD
        #     - Questions should require expert knowledge
        #     - Can use advanced vocabulary and concepts
        #     - Answer choices can be very similar
        #     - Include specific details and dates
        #     - Technical terminology is acceptable
        #     Example complexity: "What was the orbital inclination of the Apollo 11 mission?" (32.5°)
            
        #     Hint Guidelines:
        #     - Can use technical concepts
        #     - Reference specific details or relationships
        #     - Provide context clues that require subject knowledge
        #     Example hint: "This measurement relates to the angle between the spacecraft's orbit and Earth's equatorial plane."
        #     """
        # }

        difficulty_guidelines = {
            'easy': """
            Difficulty Level: EASY
            - Questions should require moderate knowledge
            - Can use some complex vocabulary
            - Answer choices may be somewhat similar
            - Include basic specific details
            - Limited use of technical terms
            Example complexity: "Which NASA mission first landed humans on the Moon?" (Apollo 11)
            
            Hint Guidelines:
            - Can use basic technical terminology
            - Reference related facts or events
            - Guide thinking without direct answers
            Example hint: "This historic mission took place in the summer of 1969!"
            """,
            'medium': """
            Difficulty Level: MEDIUM
            - Questions should require advanced knowledge
            - Use complex vocabulary and concepts
            - Answer choices can be quite similar
            - Include specific details and dates
            - Technical terminology is expected
            Example complexity: "What was the orbital inclination of the Apollo 11 mission?" (32.5°)
            
            Hint Guidelines:
            - Use technical concepts
            - Reference specific details or relationships
            - Provide context clues that require subject knowledge
            Example hint: "This measurement relates to the angle between the spacecraft's orbit and Earth's equatorial plane."
            """,
            'hard': """
            Difficulty Level: HARD
            - Questions should require expert/specialized knowledge
            - Use advanced technical vocabulary
            - Answer choices can be extremely similar
            - Include precise details, dates, and measurements
            - Complex technical terminology is expected
            Example complexity: "What specific trajectory correction maneuver did Apollo 11 use to enter lunar orbit?" (Technical detail)
            
            Hint Guidelines:
            - Use advanced technical concepts
            - Reference complex relationships and systems
            - Provide sophisticated context that requires deep subject knowledge
            Example hint: "This maneuver involved precise calculations of delta-v to achieve the correct orbital parameters."
            """
        }

        # Add uniqueness instruction
        uniqueness_instruction = """
        IMPORTANT: These questions must be completely unique and not similar to these previously used questions/answers:
        {}
        
        Do not create questions that:
        1. Ask about the same fact/concept in a different way
        2. Use the same answer as any previous question
        3. Cover the same specific event/person/item
        """.format("\n".join(f"- {q}" for q in previous_questions) if previous_questions else "None yet")
        
        # Modify the prompt to include description if provided
        subject_context = f'"{subject}"'
        if subject_description:
            subject_context += f' ({subject_description})'

        # Add to the existing prompt
        prompt = f"""Generate {count} unique {difficulty.upper()} difficulty categories for "{subject_context}".

        {difficulty_guidelines[difficulty]}

        {uniqueness_instruction}

        Special Requirements for {difficulty.upper()} difficulty:
        1. Ensure consistent difficulty level across all questions
        2. Questions should be appropriate for progression (easy->medium->hard)
        3. No trick questions or misleading information
        4. All questions should be factual, accurate, and verifiable
        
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
                    ],
                    "hint": "This planet's surface temperature is extremely hot due to its proximity to the Sun!"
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
            temperature=0.7,
            max_tokens=800, # Was 1,000 before optimization jan 8
            response_format={ "type": "json_object" }
        )

        # Parse and validate response
        data = json.loads(response.choices[0].message.content)
        categories = data['categories']

        # Validate categories (commented out jan 8 for speed optimization)
        # valid_categories = []
        # for idx, cat in enumerate(categories, 1):
        #     # Create a simplified version of question for comparison
        #     question_key = f"{cat.get('question', '').lower()} | {cat.get('answer', '').lower()}"
            
        #     validation_checks = {
        #         'has_name': bool(cat.get('name')),
        #         'has_question': bool(cat.get('question')),
        #         'has_answer': bool(cat.get('answer')),
        #         'has_choices': bool(cat.get('answer_choices')),
        #         'correct_num_choices': len(cat.get('answer_choices', [])) == 5,
        #         'name_length': len(cat.get('name', '')) <= 500,
        #         'question_length': len(cat.get('question', '')) <= 500,
        #         'answer_length': len(cat.get('answer', '')) <= 500,
        #         'has_hint': bool(cat.get('hint')),
        #         'hint_length': len(cat.get('hint', '')) <= 500,
        #         'unique_answers': len(set([cat.get('answer', '')] + cat.get('answer_choices', []))) == 6,
        #         'is_unique': question_key not in previous_questions
        #     }
            
        #     if all(validation_checks.values()):
        #         valid_categories.append(cat)
        #         # Add to previous questions set
        #         previous_questions.add(question_key)

        # if len(valid_categories) < count:
        #     return generate_categories(subject, difficulty, count, previous_questions)  # Recursively try again

        # return valid_categories[:count]
        
        valid_categories = []
        for cat in categories:
            question_key = f"{cat.get('question', '').lower()} | {cat.get('answer', '').lower()}"
            
            # Simplified validation
            if (all(cat.get(field) for field in ['name', 'question', 'answer', 'answer_choices', 'hint']) and
                len(cat['answer_choices']) == 5 and
                all(len(cat.get(field, '')) <= 500 for field in ['name', 'question', 'answer', 'hint']) and
                len(set([cat['answer']] + cat['answer_choices'])) == 6 and
                question_key not in previous_questions):
                
                valid_categories.append(cat)
                previous_questions.add(question_key)

        return valid_categories[:count] if len(valid_categories) >= count else generate_categories(
            subject, difficulty, count, previous_questions
        )

    except Exception as e:
        print(f"Error generating categories: {str(e)}")
        raise
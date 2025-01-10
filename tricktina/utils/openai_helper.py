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

def generate_difficulty_framework(subject_title: str, subject_description: str = None) -> dict:
    """Generate a difficulty framework for a given subject theme."""
    try:
        prompt = f"""Create a structured difficulty progression framework for this trivia theme:
        Title: "{subject_title}"
        {f'Description: {subject_description}' if subject_description else ''}

        For each difficulty level (Easy, Medium, Hard), provide:
        1. Main focus/approach (what aspects of the theme to explore)
        2. Knowledge depth (what players should know at this level)
        3. Topic complexity (how intricate or specialized the content should be)
        4. Learning value (what insights players should gain)
        5. Engagement strategy (how to keep it challenging yet achievable)

        The framework should ensure:
        - Natural progression across difficulties
        - Clear distinction between levels
        - Maintains the theme's intrigue
        - Builds knowledge systematically
        - Creates "aha!" moments at each level

        Return as JSON with this exact structure:
        {{
            "easy": {{
                "focus": "Main theme aspects to cover",
                "knowledge": "Expected player knowledge level",
                "complexity": "Topic depth and intricacy",
                "learning": "Key insights for players",
                "engagement": "How to make it accessible yet interesting"
            }},
            "medium": {{
                "focus": "...",
                "knowledge": "...",
                "complexity": "...",
                "learning": "...",
                "engagement": "..."
            }},
            "hard": {{
                "focus": "...",
                "knowledge": "...",
                "complexity": "...",
                "learning": "...",
                "engagement": "..."
            }}
        }}"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert at creating engaging, well-structured trivia progression frameworks."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=750,
            response_format={ "type": "json_object" }
        )

        try:
            # Print raw response for debugging
            print("Raw OpenAI response:")
            print(response.choices[0].message.content)
            
            framework = json.loads(response.choices[0].message.content)
            
            # Validate framework structure
            required_keys = ['easy', 'medium', 'hard']
            required_subkeys = ['focus', 'knowledge', 'complexity', 'learning', 'engagement']
            
            for key in required_keys:
                if key not in framework:
                    raise ValueError(f"Missing difficulty level: {key}")
                for subkey in required_subkeys:
                    if subkey not in framework[key]:
                        raise ValueError(f"Missing {subkey} in {key} framework")

            return framework

        except json.JSONDecodeError as e:
            print(f"JSON parsing error at line {e.lineno}, column {e.colno}")
            print(f"Error message: {str(e)}")
            raise
        except Exception as e:
            print(f"Validation error: {str(e)}")
            raise

    except Exception as e:
        print(f"Error generating difficulty framework: {str(e)}")
        raise

# def generate_categories(
#     subject: str, 
#     difficulty: str = 'medium', 
#     count: int = 5, 
#     previous_questions=None, 
#     subject_description: str = None,
#     difficulty_framework: dict = None
# ) -> list[dict]:
#     """
#     Modified to ensure consistent difficulty progression and appropriate challenge levels
#     with prevention of duplicate questions across difficulty levels
#     """
#     if previous_questions is None:
#         previous_questions = set()
        
#     try:
#         # Use provided framework if available, otherwise fall back to default guidelines
#         if difficulty_framework and difficulty in difficulty_framework:
#             framework = difficulty_framework[difficulty]
#             difficulty_guidelines = {
#                 difficulty: f"""
#                 Difficulty Level: {difficulty.upper()}
#                 - Focus: {framework['focus']}
#                 - Knowledge Required: {framework['knowledge']}
#                 - Complexity Level: {framework['complexity']}
#                 - Learning Goals: {framework['learning']}
#                 - Engagement Approach: {framework['engagement']}
                
#                 Question Guidelines:
#                 - Match the complexity and knowledge level described above
#                 - Create engaging questions that align with the focus
#                 - Ensure answer choices reflect the appropriate difficulty
#                 - Include hints that match the knowledge level
#                 """
#             }
#         else:
#             # Existing default difficulty_guidelines dictionary remains as fallback
#             difficulty_guidelines = {
#                 'easy': """
#                 Difficulty Level: EASY
#                 - Questions should be basic knowledge and straightforward
#                 - Use simple vocabulary and clear context
#                 - Answer choices should be clearly distinct
#                 - Focus on fundamental concepts
#                 - Avoid technical terminology
#                 Example complexity: "Which planet is closest to the Sun?" (Mercury)
                
#                 Hint Guidelines:
#                 - Use simple, straightforward language
#                 - Point to basic facts or common knowledge
#                 - Help narrow down the options without giving away the answer
#                 Example hint: "This planet's surface is extremely hot due to its proximity to the Sun!"
#                 """,
#                 'medium': """
#                 Difficulty Level: MEDIUM
#                 - Questions should require deeper knowledge
#                 - Can use more complex vocabulary
#                 - Answer choices can be more similar
#                 - Include some specific details
#                 - Moderate use of technical terms
#                 Example complexity: "Which NASA mission first landed humans on the Moon?" (Apollo 11)
                
#                 Hint Guidelines:
#                 - Can use more specific terminology
#                 - Reference related events or facts
#                 - Guide thinking process without direct answers
#                 Example hint: "This historic mission took place in the same year as Woodstock!"
#                 """,
#                 'hard': """
#                 Difficulty Level: HARD
#                 - Questions should require expert knowledge
#                 - Can use advanced vocabulary and concepts
#                 - Answer choices can be very similar
#                 - Include specific details and dates
#                 - Technical terminology is acceptable
#                 Example complexity: "What was the orbital inclination of the Apollo 11 mission?" (32.5°)
                
#                 Hint Guidelines:
#                 - Can use technical concepts
#                 - Reference specific details or relationships
#                 - Provide context clues that require subject knowledge
#                 Example hint: "This measurement relates to the angle between the spacecraft's orbit and Earth's equatorial plane."
#                 """
#             }

#         # Add uniqueness instruction
#         uniqueness_instruction = """
#         IMPORTANT: These questions must be completely unique and not similar to these previously used questions/answers:
#         {}
        
#         Do not create questions that:
#         1. Ask about the same fact/concept in a different way
#         2. Use the same answer as any previous question
#         3. Cover the same specific event/person/item
#         """.format("\n".join(f"- {q}" for q in previous_questions) if previous_questions else "None yet")
        
#         # Modify the prompt to include description if provided
#         subject_context = f'"{subject}"'
#         if subject_description:
#             subject_context += f' ({subject_description})'

#         # Add to the existing prompt
#         prompt = f"""Generate {count} unique {difficulty.upper()} difficulty categories for "{subject_context}".

#         {difficulty_guidelines[difficulty]}

#         {uniqueness_instruction}

#         Special Requirements for {difficulty.upper()} difficulty:
#         1. Ensure consistent difficulty level across all questions
#         2. Questions should be appropriate for progression (easy->medium->hard)
#         3. No trick questions or misleading information
#         4. All questions should be factual, accurate, and verifiable
        
#         For each category:
#         1. Create a short, topical name (2-5 words)
#         2. Write an engaging question in your voice
#         3. Provide the correct answer
#         4. Generate 5 highly plausible but incorrect answer choices

#         Return the response as a JSON array of exactly {count} categories, each with:
#         - name: short topic name
#         - question: your engaging question
#         - answer: correct answer
#         - answer_choices: array of 5 incorrect answers

#         Example format:
#         {{
#             "categories": [
#                 {{
#                     "name": "Solar System Basics",
#                     "question": "Which planet is closest to the Sun?",
#                     "answer": "Mercury",
#                     "answer_choices": [
#                         "Venus",
#                         "Mars",
#                         "Earth",
#                         "Jupiter",
#                         "Saturn"
#                     ],
#                     "hint": "This planet's surface temperature is extremely hot due to its proximity to the Sun!"
#                 }}
#             ]
#         }}"""

#         response = client.chat.completions.create(
#             model="gpt-4o",
#             messages=[
#                 {
#                     "role": "system",
#                     "content": get_system_prompt()
#                 },
#                 {"role": "user", "content": prompt}
#             ],
#             temperature=0.7,
#             max_tokens=800, # Was 1,000 before optimization jan 8
#             response_format={ "type": "json_object" }
#         )

#         # Parse and validate response
#         data = json.loads(response.choices[0].message.content)
#         categories = data['categories']

#         valid_categories = []
#         for idx, cat in enumerate(categories, 1):
#             # Create a simplified version of question for comparison
#             question_key = f"{cat.get('question', '').lower()} | {cat.get('answer', '').lower()}"
            
#             validation_checks = {
#                 'has_name': bool(cat.get('name')),
#                 'has_question': bool(cat.get('question')),
#                 'has_answer': bool(cat.get('answer')),
#                 'has_choices': bool(cat.get('answer_choices')),
#                 'correct_num_choices': len(cat.get('answer_choices', [])) == 5,
#                 'name_length': len(cat.get('name', '')) <= 500,
#                 'question_length': len(cat.get('question', '')) <= 500,
#                 'answer_length': len(cat.get('answer', '')) <= 500,
#                 'has_hint': bool(cat.get('hint')),
#                 'hint_length': len(cat.get('hint', '')) <= 500,
#                 'unique_answers': len(set([cat.get('answer', '')] + cat.get('answer_choices', []))) == 6,
#                 'is_unique': question_key not in previous_questions
#             }
            
#             if all(validation_checks.values()):
#                 valid_categories.append(cat)
#                 # Add to previous questions set
#                 previous_questions.add(question_key)

#         if len(valid_categories) < count:
#             return generate_categories(subject, difficulty, count, previous_questions)  # Recursively try again

#         return valid_categories[:count]

#     except Exception as e:
#         print(f"Error generating categories: {str(e)}")
#         raise

def generate_categories(
    subject: str, 
    difficulty: str = 'medium', 
    count: int = 5, 
    subject_description: str = None,
    difficulty_framework: dict = None,
    previous_content: str = None  # New parameter
) -> list[dict]:
    """Generate trivia categories with specified difficulty framework"""
    try:
        # Use provided framework if available, otherwise fall back to default guidelines
        print("Using the new framework")
        if difficulty_framework and difficulty in difficulty_framework:
            framework = difficulty_framework[difficulty]
            difficulty_guidelines = {
                difficulty: f"""
                Difficulty Level: {difficulty.upper()}
                - Focus: {framework['focus']}
                - Knowledge Required: {framework['knowledge']}
                - Complexity Level: {framework['complexity']}
                - Learning Goals: {framework['learning']}
                - Engagement Approach: {framework['engagement']}
                
                Question Guidelines:
                - Match the complexity and knowledge level described above
                - Create engaging questions that align with the focus
                - Ensure answer choices reflect the appropriate difficulty
                - Include hints that match the knowledge level
                """
            }
        else:
            # Existing default difficulty_guidelines dictionary remains as fallback
            print("Using the fallback framework")
            difficulty_guidelines = {
                'easy': """
                Difficulty Level: EASY
                - Questions should be basic knowledge and straightforward
                - Use simple vocabulary and clear context
                - Answer choices should be clearly distinct
                - Focus on fundamental concepts
                - Avoid technical terminology
                Example complexity: "Which planet is closest to the Sun?" (Mercury)
                
                Hint Guidelines:
                - Use simple, straightforward language
                - Point to basic facts or common knowledge
                - Help narrow down the options without giving away the answer
                Example hint: "This planet's surface is extremely hot due to its proximity to the Sun!"
                """,
                'medium': """
                Difficulty Level: MEDIUM
                - Questions should require deeper knowledge
                - Can use more complex vocabulary
                - Answer choices can be more similar
                - Include some specific details
                - Moderate use of technical terms
                Example complexity: "Which NASA mission first landed humans on the Moon?" (Apollo 11)
                
                Hint Guidelines:
                - Can use more specific terminology
                - Reference related events or facts
                - Guide thinking process without direct answers
                Example hint: "This historic mission took place in the same year as Woodstock!"
                """,
                'hard': """
                Difficulty Level: HARD
                - Questions should require expert knowledge
                - Can use advanced vocabulary and concepts
                - Answer choices can be very similar
                - Include specific details and dates
                - Technical terminology is acceptable
                Example complexity: "What was the orbital inclination of the Apollo 11 mission?" (32.5°)
                
                Hint Guidelines:
                - Can use technical concepts
                - Reference specific details or relationships
                - Provide context clues that require subject knowledge
                Example hint: "This measurement relates to the angle between the spacecraft's orbit and Earth's equatorial plane."
                """
            }
        
        # Modify the prompt to include description and previous content
        subject_context = f'"{subject}"'
        if subject_description:
            subject_context += f' ({subject_description})'

        # Build the complete prompt
        prompt = f"""Generate {count} unique {difficulty.upper()} difficulty categories for "{subject_context}".

        {difficulty_guidelines[difficulty]}

        {previous_content if previous_content else ''}

        Special Requirements for {difficulty.upper()} difficulty:
        1. Ensure consistent difficulty level across all questions
        2. Questions should be appropriate for progression (easy->medium->hard)
        3. No trick questions or misleading information
        4. All questions should be factual, accurate, and verifiable
        5. DO NOT use any topics or answers from the previous difficulty levels listed above
        
        For each category, you MUST provide:
        1. Create a short, topical name (2-5 words)
        2. Write an engaging question in your voice
        3. Provide the correct answer
        4. Generate 5 highly plausible but incorrect answer choices
        5. A hint that helps guide thinking without giving away the answer
        
        IMPORTANT: 
        - Each category MUST have a hint
        - Questions must be completely different from any listed above
        - Even related topics must be avoided (e.g., if "Moon Landing" was used, avoid all Apollo missions)

        Return the response as a JSON array of exactly {count} categories, each with:
        - name: short topic name
        - question: your engaging question
        - answer: correct answer
        - answer_choices: array of 5 incorrect answers
        - hint: helpful hint matching the difficulty level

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
            max_tokens=800,
            response_format={ "type": "json_object" }
        )

        # Parse and validate response
        data = json.loads(response.choices[0].message.content)
        categories = data['categories']

        print(f"Received {len(categories)} categories, validating...")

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
                'has_hint': bool(cat.get('hint')),
                'hint_length': len(cat.get('hint', '')) <= 500,
                'unique_answers': len(set([cat.get('answer', '')] + cat.get('answer_choices', []))) == 6
            }
            
            # Print failed validations
            failed_checks = [check for check, passed in validation_checks.items() if not passed]
            if failed_checks:
                print(f"\nCategory {idx} failed validations:")
                for check in failed_checks:
                    print(f"- {check}")
                print(f"Category data: {cat}")
            
            if all(validation_checks.values()):
                valid_categories.append(cat)

        print(f"\nValidated {len(valid_categories)} of {len(categories)} categories")
        
        if len(valid_categories) < count:
            print(f"Not enough valid categories ({len(valid_categories)}), trying again...")
            return generate_categories(subject, difficulty, count, subject_description, difficulty_framework)

        return valid_categories[:count]

    except Exception as e:
        print(f"Error generating categories: {str(e)}")
        raise
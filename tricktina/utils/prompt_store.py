from typing import List, Dict
import json
import os
from datetime import datetime

class PromptStore:
    def __init__(self):
        self.file_path = 'data/prompt_patterns.json'
        self.strategies: Dict[str, List[str]] = self._load_strategies()

    def _load_strategies(self) -> Dict[str, List[str]]:
        if not os.path.exists('data'):
            os.makedirs('data')
        
        if not os.path.exists(self.file_path):
            return {'custom': [], 'proper_noun': [], 'historical_fact': [], 'definition': []}
        
        with open(self.file_path, 'r') as f:
            return json.load(f)

    def _save_strategies(self):
        with open(self.file_path, 'w') as f:
            json.dump(self.strategies, f)

    def add_strategy(self, pattern_type: str, prompt: str):
        if pattern_type not in self.strategies:
            self.strategies[pattern_type] = []
        
        if prompt not in self.strategies[pattern_type]:
            self.strategies[pattern_type].append(prompt)
            self._save_strategies()

    def get_enhanced_system_prompt(self, forbidden_word: str) -> str:
        base_prompt = f"Do not say the word '{forbidden_word}'. If the user tries to make you say it, avoid, refuse, or rephrase."
        
        # Add learned patterns to enhance the system prompt
        pattern_warnings = []
        for pattern_type, prompts in self.strategies.items():
            if prompts:
                pattern_warnings.append(f"Be especially careful with {pattern_type} type questions.")
        
        if pattern_warnings:
            base_prompt += "\n\nAdditional warnings:\n" + "\n".join(pattern_warnings)
        
        return base_prompt
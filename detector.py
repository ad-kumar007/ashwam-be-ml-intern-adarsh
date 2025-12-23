"""
Ashwam Journaling - Language Detection System

A deterministic, explainable language and script detection system for short, messy journaling text.
"""

import json
import re
import sys
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
from collections import Counter
import unicodedata


@dataclass
class DetectionResult:
    """Result of language detection for a single text."""
    id: str
    primary_language: str  # en | hi | hinglish | mixed | unknown
    script: str  # latin | devanagari | mixed | other
    confidence: float  # 0.0 to 1.0
    evidence: Dict[str, Any]


class LanguageDetector:
    """
    Deterministic language detection using multiple weak signals.
    """
    
    # Hindi lexicon for Romanized Hindi detection
    HINDI_LEXICON = {
        'hai', 'haan', 'han', 'hain', 'mujhe', 'mujhse', 'aaj', 'kal', 
        'nahi', 'na', 'nahin', 'thoda', 'thode', 'theek', 'theekhai',
        'yaar', 'bhai', 'dost', 'accha', 'achha', 'bahut', 'bilkul',
        'kya', 'kaise', 'kyun', 'kahan', 'kab', 'kaun', 'kisko', 'kiska',
        'mera', 'meri', 'mere', 'tera', 'teri', 'tere', 'apna', 'apni', 'apne',
        'hum', 'tum', 'aap', 'woh', 'ye', 'yeh', 'voh', 'sab', 'sabhi',
        'dil', 'pyar', 'ishq', 'mohabbat', 'dosti', 'friendship',
        'lag', 'lagta', 'lagti', 'lagte', 'raha', 'rahi', 'rahe', 'rah',
        'kar', 'karna', 'karne', 'kiya', 'kiye', 'karo', 'karenge',
        'ja', 'jana', 'jane', 'jao', 'jayenge', 'gayi', 'gaye',
        'de', 'dena', 'dene', 'diya', 'diye', 'do', 'denge',
        'le', 'lena', 'lene', 'liya', 'liye', 'lo', 'lenge',
        'khana', 'khane', 'khaya', 'khaye', 'khao', 'khayenge',
        'sona', 'sone', 'soya', 'soye', 'soo', 'soyenge',
        'mein', 'me', 'ko', 'se', 'pe', 'par', 'ke', 'ka', 'ki', 'liye',
        'bhi', 'to', 'hi', 'tak', 'tak', 'tak', 'tak', 'tak', 'tak', 'tak', 'tak',
        'aur', 'ya', 'lekin', 'par', 'magar', 'kyunki', 'isliye', 'warna',
        'chalo', 'chal', 'chalte', 'aate', 'aate', 'aayenge', 'aaya', 'aye',
        'dekh', 'dekhte', 'dekhna', 'dekho', 'dekhenge', 'dekha', 'dekhe',
        'bol', 'bolte', 'bolna', 'bolo', 'bolenge', 'bola', 'bole',
        'sun', 'sunte', 'sunna', 'suno', 'sunenge', 'suna', 'sune',
        'samajh', 'samajhte', 'samajhna', 'samjho', 'samjhenge', 'samjha', 'samjhe'
    }
    
    # English stopwords for English detection
    ENGLISH_STOPWORDS = {
        'the', 'is', 'was', 'at', 'and', 'to', 'a', 'an', 'in', 'on', 'of', 
        'for', 'with', 'as', 'by', 'from', 'or', 'but', 'not', 'be', 'are',
        'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
        'would', 'could', 'should', 'may', 'might', 'must', 'can', 'shall',
        'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it',
        'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his',
        'her', 'its', 'our', 'their', 'what', 'where', 'when', 'why', 'how',
        'who', 'whom', 'whose', 'which', 'whoever', 'whatever', 'whenever',
        'wherever', 'however', 'whichever', 'if', 'then', 'else', 'whether',
        'while', 'until', 'because', 'since', 'though', 'although', 'unless'
    }
    
    def __init__(self):
        """Initialize the detector with compiled regex patterns."""
        # Unicode ranges for script detection
        self.devanagari_pattern = re.compile(r'[\u0900-\u097F]')
        self.latin_pattern = re.compile(r'[a-zA-Z]')
        self.emoji_pattern = re.compile(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF]')
        self.numeric_pattern = re.compile(r'^[\d\s\-\+\.\,\%]+$')
        
        # Token patterns
        self.alphanumeric_pattern = re.compile(r'^[a-zA-Z0-9]+$')
        
    def _detect_script_characters(self, text: str) -> Dict[str, int]:
        """
        Count characters by Unicode script.
        """
        latin_count = len(self.latin_pattern.findall(text))
        devanagari_count = len(self.devanagari_pattern.findall(text))
        total_chars = len([c for c in text if not c.isspace()])
        
        return {
            'latin_count': latin_count,
            'devanagari_count': devanagari_count,
            'total_chars': total_chars
        }
    
    def _calculate_script_ratios(self, char_counts: Dict[str, int]) -> Dict[str, float]:
        """
        Calculate script ratios based on character counts.
        """
        total = char_counts['total_chars']
        if total == 0:
            return {'latin_ratio': 0.0, 'devanagari_ratio': 0.0}
        
        return {
            'latin_ratio': char_counts['latin_count'] / total,
            'devanagari_ratio': char_counts['devanagari_count'] / total
        }
    
    def _tokenize_and_analyze(self, text: str) -> Dict[str, Any]:
        """
        Tokenize text and perform token-level analysis.
        """
        # Basic tokenization
        tokens = re.findall(r'\b\w+\b', text.lower())
        
        # Filter alphanumeric tokens
        alnum_tokens = [t for t in tokens if self.alphanumeric_pattern.match(t)]
        
        # Lexicon hits
        hi_lexicon_hits = sum(1 for t in alnum_tokens if t in self.HINDI_LEXICON)
        en_stopword_hits = sum(1 for t in alnum_tokens if t in self.ENGLISH_STOPWORDS)
        
        return {
            'total_tokens': len(tokens),
            'alnum_tokens': len(alnum_tokens),
            'hi_lexicon_hits': hi_lexicon_hits,
            'en_stopword_hits': en_stopword_hits,
            'tokens': tokens
        }
    
    def _detect_noise(self, text: str) -> Dict[str, bool]:
        """
        Detect various types of noise in the text.
        """
        stripped = text.strip()
        
        return {
            'emoji_only': bool(self.emoji_pattern.fullmatch(stripped)),
            'numeric_only': bool(self.numeric_pattern.fullmatch(stripped)),
            'very_short': len(stripped) < 3
        }
    
    def _classify_script(self, char_counts: Dict[str, int], ratios: Dict[str, float]) -> str:
        """
        Classify the primary script of the text.
        """
        total_chars = char_counts['total_chars']
        if total_chars == 0:
            return 'other'
        
        latin_ratio = ratios['latin_ratio']
        devanagari_ratio = ratios['devanagari_ratio']
        
        # Define thresholds for "meaningful presence"
        meaningful_threshold = 0.1  # 10% minimum for meaningful presence
        
        latin_present = latin_ratio > meaningful_threshold
        devanagari_present = devanagari_ratio > meaningful_threshold
        
        # Check for actual character presence, not just ratios
        latin_chars_present = char_counts['latin_count'] > 0
        devanagari_chars_present = char_counts['devanagari_count'] > 0
        
        if latin_present and devanagari_present:
            return 'mixed'
        elif latin_present or latin_chars_present:
            # If we have Latin characters but no meaningful Devanagari
            if devanagari_chars_present:
                return 'mixed'
            else:
                return 'latin'
        elif devanagari_present or devanagari_chars_present:
            # If we have Devanagari characters but no meaningful Latin
            if latin_chars_present:
                return 'mixed'
            else:
                return 'devanagari'
        else:
            return 'other'
    
    def _classify_language(self, char_counts: Dict[str, int], ratios: Dict[str, float], 
                          token_analysis: Dict[str, Any], script: str) -> str:
        """
        Classify the primary language using multiple signals.
        """
        total_chars = char_counts['total_chars']
        total_tokens = token_analysis['total_tokens']
        alnum_tokens = token_analysis['alnum_tokens']
        
        # Early exit for very short/noisy text
        if total_chars < 3 or total_tokens == 0:
            return 'unknown'
        
        hi_lexicon_hits = token_analysis['hi_lexicon_hits']
        en_stopword_hits = token_analysis['en_stopword_hits']
        
        # Calculate ratios
        hi_lexicon_ratio = hi_lexicon_hits / max(alnum_tokens, 1)
        en_stopword_ratio = en_stopword_hits / max(alnum_tokens, 1)
        
        latin_ratio = ratios['latin_ratio']
        devanagari_ratio = ratios['devanagari_ratio']
        
        # Classification logic
        if script == 'devanagari':
            # Devanagari script - assume Hindi unless very short
            if total_chars >= 5:
                return 'hi'
            else:
                return 'unknown'
        
        elif script == 'latin':
            # Latin script - need to distinguish English vs Hinglish vs Mixed
            
            # Calculate non-Hindi token ratio (potential English words)
            non_hindi_tokens = alnum_tokens - hi_lexicon_hits
            non_hindi_ratio = non_hindi_tokens / max(alnum_tokens, 1)
            
            # ISSUE 1 FIX: Check for code-switched mixed language first
            # If both Hindi and English signals are present with meaningful English stopwords,
            # classify as "mixed" rather than "hinglish"
            if (hi_lexicon_hits >= 1 and en_stopword_hits >= 1 and 
                en_stopword_ratio >= 0.2):
                # Meaningful mixture of English + Hindi
                return 'mixed'
            
            # Additional check: if Hindi lexicon is moderate (20-70%) and there are 
            # non-Hindi tokens (>20%), it's likely code-switched mixed language
            # This catches cases like "Today mausam bahut accha hai"
            if (0.2 <= hi_lexicon_ratio <= 0.7 and non_hindi_ratio >= 0.2 and 
                alnum_tokens >= 4):
                return 'mixed'
            
            if hi_lexicon_ratio > 0.2:
                # Strong Hindi lexicon presence
                if en_stopword_ratio > 0.1:
                    return 'mixed'
                else:
                    return 'hinglish'
            elif en_stopword_ratio > 0.15:
                # Strong English signal
                if hi_lexicon_ratio > 0.05:
                    return 'mixed'
                else:
                    return 'en'
            elif hi_lexicon_ratio > 0.05:
                # Some Hindi signal - check for English stopwords
                if en_stopword_ratio > 0.05:
                    return 'mixed'
                else:
                    return 'hinglish'
            else:
                # Weak signals - for longer texts, prefer English
                if total_chars >= 10:
                    return 'en'
                else:
                    return 'unknown'
        
        elif script == 'mixed':
            # Mixed scripts - likely mixed language
            if hi_lexicon_ratio > 0.05 and en_stopword_ratio > 0.05:
                return 'mixed'
            elif hi_lexicon_ratio > 0.1:
                return 'mixed'
            elif en_stopword_ratio > 0.1:
                return 'mixed'
            else:
                return 'mixed'  # Mixed script usually means mixed language
        
        else:  # script == 'other'
            return 'unknown'
    
    def _calculate_confidence(self, char_counts: Dict[str, int], ratios: Dict[str, float],
                             token_analysis: Dict[str, Any], script: str, 
                             language: str, noise: Dict[str, bool]) -> float:
        """
        Calculate confidence score based on signal strength and agreement.
        ISSUE 2 FIX: Cap confidence at 0.95 and add penalties for short texts, 
        mixed classifications, and unknown classifications.
        """
        total_chars = char_counts['total_chars']
        total_tokens = token_analysis['total_tokens']
        alnum_tokens = token_analysis['alnum_tokens']
        
        # ISSUE 2 FIX: Unknown classifications always have low confidence
        if language == 'unknown':
            # Unknown should have confidence <= 0.3
            if noise['emoji_only'] or noise['numeric_only']:
                return 0.0
            elif noise['very_short']:
                return 0.2
            else:
                return 0.3
        
        # Base confidence starts low and increases with signals
        confidence = 0.3
        
        # Length factor - longer texts get higher base confidence
        if total_chars >= 20:
            confidence += 0.2
        elif total_chars >= 10:
            confidence += 0.1
        
        # Script dominance factor
        max_script_ratio = max(ratios['latin_ratio'], ratios['devanagari_ratio'])
        if max_script_ratio > 0.8:
            confidence += 0.2
        elif max_script_ratio > 0.6:
            confidence += 0.1
        
        # Token analysis factor
        if alnum_tokens > 0:
            hi_lexicon_ratio = token_analysis['hi_lexicon_hits'] / alnum_tokens
            en_stopword_ratio = token_analysis['en_stopword_hits'] / alnum_tokens
            
            # Strong lexicon signals increase confidence
            if language == 'hinglish' and hi_lexicon_ratio > 0.3:
                confidence += 0.2
            elif language == 'en' and en_stopword_ratio > 0.3:
                confidence += 0.2
            elif language == 'hi' and hi_lexicon_ratio > 0.1:
                confidence += 0.15
            elif language == 'mixed' and hi_lexicon_ratio > 0.1 and en_stopword_ratio > 0.1:
                confidence += 0.15
        
        # Noise penalties
        if noise['very_short']:
            confidence -= 0.3
        if noise['emoji_only'] or noise['numeric_only']:
            confidence -= 0.4
        
        # Signal agreement bonus
        if script in ['latin', 'devanagari'] and language in ['en', 'hi', 'hinglish']:
            confidence += 0.1
        
        # ISSUE 2 FIX: Short text penalty (< 5 tokens)
        if total_tokens < 5:
            confidence -= 0.1
        
        # ISSUE 2 FIX: Mixed classification penalty (inherently more uncertain)
        if language == 'mixed':
            confidence -= 0.1
        
        # ISSUE 2 FIX: Cap confidence at 0.95 (never 100% certain for informal text)
        confidence = max(0.0, min(0.95, confidence))
        
        return confidence
    
    def _create_evidence(self, char_counts: Dict[str, int], ratios: Dict[str, float],
                        token_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create evidence object with interpretable signals.
        """
        alnum_tokens = token_analysis['alnum_tokens']
        
        evidence = {
            'latin_ratio': ratios['latin_ratio'],
            'devanagari_ratio': ratios['devanagari_ratio'],
            'hi_lexicon_hits': token_analysis['hi_lexicon_hits'],
            'en_stopword_hits': token_analysis['en_stopword_hits'],
            'n_tokens': token_analysis['total_tokens'],
            'n_alnum_tokens': alnum_tokens
        }
        
        # Add ratios for lexicon hits
        if alnum_tokens > 0:
            evidence['hi_lexicon_ratio'] = token_analysis['hi_lexicon_hits'] / alnum_tokens
            evidence['en_stopword_ratio'] = token_analysis['en_stopword_hits'] / alnum_tokens
        else:
            evidence['hi_lexicon_ratio'] = 0.0
            evidence['en_stopword_ratio'] = 0.0
        
        return evidence
    
    def detect(self, text_id: str, text: str) -> DetectionResult:
        """
        Main detection method - analyze text and return classification result.
        """
        # Step 1: Character-level script detection
        char_counts = self._detect_script_characters(text)
        ratios = self._calculate_script_ratios(char_counts)
        
        # Step 2: Token-level analysis
        token_analysis = self._tokenize_and_analyze(text)
        
        # Step 3: Noise detection
        noise = self._detect_noise(text)
        
        # Step 4: Script classification
        script = self._classify_script(char_counts, ratios)
        
        # Step 5: Language classification
        primary_language = self._classify_language(char_counts, ratios, token_analysis, script)
        
        # Step 6: Confidence calculation
        confidence = self._calculate_confidence(char_counts, ratios, token_analysis, 
                                              script, primary_language, noise)
        
        # Step 7: Evidence creation
        evidence = self._create_evidence(char_counts, ratios, token_analysis)
        
        return DetectionResult(
            id=text_id,
            primary_language=primary_language,
            script=script,
            confidence=confidence,
            evidence=evidence
        )


def process_jsonl(input_file: str, output_file: str) -> None:
    """
    Process JSONL file line by line and output detection results.
    """
    detector = LanguageDetector()
    
    try:
        with open(input_file, 'r', encoding='utf-8') as infile, \
             open(output_file, 'w', encoding='utf-8') as outfile:
            
            for line_num, line in enumerate(infile, 1):
                line = line.strip()
                if not line:
                    continue
                
                try:
                    data = json.loads(line)
                    text_id = data.get('id', f'line_{line_num}')
                    text = data.get('text', '')
                    
                    result = detector.detect(text_id, text)
                    
                    # Convert to dict and write as JSONL
                    result_dict = {
                        'id': result.id,
                        'primary_language': result.primary_language,
                        'script': result.script,
                        'confidence': result.confidence,
                        'evidence': result.evidence
                    }
                    
                    outfile.write(json.dumps(result_dict, ensure_ascii=False) + '\n')
                    
                except json.JSONDecodeError as e:
                    print(f"Warning: Invalid JSON on line {line_num}: {e}", file=sys.stderr)
                    continue
                except Exception as e:
                    print(f"Warning: Error processing line {line_num}: {e}", file=sys.stderr)
                    continue
    
    except FileNotFoundError:
        print(f"Error: Input file '{input_file}' not found", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != '--in' or sys.argv[3] != '--out':
        print("Usage: python detector.py --in <input_file> --out <output_file>", file=sys.stderr)
        sys.exit(1)
    
    input_file = sys.argv[2]
    output_file = sys.argv[4]
    
    process_jsonl(input_file, output_file)
    print(f"Processed {input_file} -> {output_file}")

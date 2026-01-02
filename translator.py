"""Translation engine with adaptive chunking and LLM API integration."""
import os
import time
import json
from typing import List, Dict, Optional
from openai import OpenAI
import tiktoken
import httpx


class Translator:
    """Translator using LLM API with adaptive chunking."""
    
    # Qwen supports 1 million tokens context window
    MAX_TOKENS = 1_000_000
    # Reserve tokens for prompt and response
    RESERVED_TOKENS = 50_000
    # Effective threshold for chunking (standard models)
    CHUNK_THRESHOLD = MAX_TOKENS - RESERVED_TOKENS
    
    # MT models have much lower limits (conservative estimate)
    MT_MAX_TOKENS = 6_000  # Conservative limit for qwen-mt models
    MT_RESERVED_TOKENS = 2_000  # Reserve for response
    MT_CHUNK_THRESHOLD = MT_MAX_TOKENS - MT_RESERVED_TOKENS
    
    def __init__(self, api_base_url: str, api_key: str, model: str = "qwen-mt-flash", 
                 source_lang: str = "auto", target_lang: str = "English", timeout: float = 300.0):
        """Initialize translator with API configuration.
        
        Args:
            api_base_url: Base URL for the OpenAI-compatible API
            api_key: API key for authentication
            model: Model name (default: qwen-mt-flash)
            source_lang: Source language for translation (default: auto)
            target_lang: Target language for translation (default: English)
            timeout: Request timeout in seconds (default: 300.0)
        """
        # Configure timeout with separate connection and read timeouts
        # Connection timeout handles SSL handshake, read timeout handles request/response
        timeout_config = httpx.Timeout(timeout, connect=30.0)  # 30s for connection/SSL, full timeout for read
        self.client = OpenAI(
            base_url=api_base_url,
            api_key=api_key,
            timeout=timeout_config,
            http_client=httpx.Client(timeout=timeout_config)
        )
        self.model = model
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.timeout = timeout
        self.use_translation_options = model.startswith("qwen-mt")  # Use translation options for MT models
        self.encoding = tiktoken.get_encoding("cl100k_base")  # Common encoding for token counting
        
        # Set appropriate chunk threshold based on model type
        if self.use_translation_options:
            self.chunk_threshold = self.MT_CHUNK_THRESHOLD
            print(f"  Using MT model chunk threshold: {self.chunk_threshold} tokens")
        else:
            self.chunk_threshold = self.CHUNK_THRESHOLD
            print(f"  Using standard model chunk threshold: {self.chunk_threshold} tokens")
        
    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for a given text.
        
        Args:
            text: Text to estimate tokens for
            
        Returns:
            Estimated token count
        """
        try:
            return len(self.encoding.encode(text))
        except Exception:
            # Fallback: rough estimate (1 token ≈ 4 characters for Chinese/English)
            return len(text) // 4
    
    def translate_text(self, text: str, max_retries: int = 3, retry_delay: float = 1.0) -> str:
        """Translate a chunk of text using the LLM API.
        
        Args:
            text: Text to translate
            max_retries: Maximum number of retry attempts
            retry_delay: Delay between retries in seconds
            
        Returns:
            Translated text
            
        Raises:
            Exception: If translation fails after all retries
        """
        if not text or not text.strip():
            print("  Warning: Empty text provided for translation, returning empty string")
            return ""
        
        # For translation-optimized models, use simpler prompt with translation_options
        if self.use_translation_options:
            messages = [
                {"role": "user", "content": text}
            ]
            extra_body = {
                "translation_options": {
                    "source_lang": self.source_lang,
                    "target_lang": self.target_lang
                }
            }
        else:
            # For regular models, use detailed prompt
            prompt = f"""You are a professional translator. Translate the following Chinese text to English. 
Preserve the meaning, tone, and style. Maintain paragraph breaks and formatting.

Chinese text:
{text}

English translation:"""
            messages = [
                {"role": "system", "content": "You are a professional translator specializing in Chinese to English translation."},
                {"role": "user", "content": prompt}
            ]
            extra_body = None
        
        for attempt in range(max_retries):
            try:
                create_params = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.3,
                }
                
                if extra_body:
                    create_params["extra_body"] = extra_body
                else:
                    create_params["max_tokens"] = None  # Let the model decide based on context
                
                print(f"  Sending translation request to API (attempt {attempt + 1}/{max_retries})...")
                response = self.client.chat.completions.create(**create_params)
                
                if not response or not response.choices:
                    raise Exception("API returned empty response")
                
                translated_text = response.choices[0].message.content
                
                if translated_text is None:
                    raise Exception("API returned None for translated text")
                
                translated_text = translated_text.strip()
                
                if not translated_text:
                    print(f"  ⚠ Warning: API returned empty translation text")
                    print(f"  Original text length: {len(text)} chars")
                    return ""
                
                # Log raw translation text
                print(f"  ✓ Translation received ({len(translated_text)} chars)")
                print(f"  Preview (first 500 chars):")
                print(f"  {'-' * 60}")
                preview = translated_text[:500] + "..." if len(translated_text) > 500 else translated_text
                print(f"  {preview}")
                print(f"  {'-' * 60}")
                
                return translated_text
                
            except Exception as e:
                error_msg = str(e)
                print(f"  ✗ Translation attempt {attempt + 1}/{max_retries} failed: {error_msg}")
                
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                    print(f"  Retrying in {wait_time:.1f}s...")
                    time.sleep(wait_time)
                else:
                    import traceback
                    print(f"  Full error traceback:")
                    traceback.print_exc()
                    raise Exception(f"Translation failed after {max_retries} attempts. Last error: {error_msg}")
    
    def translate_chapter(self, chapter_text: str, chapter_id: str = "") -> str:
        """Translate a chapter with adaptive chunking.
        
        Args:
            chapter_text: Text content of the chapter
            chapter_id: Optional chapter identifier for logging
            
        Returns:
            Translated chapter text
        """
        token_count = self.estimate_tokens(chapter_text)
        
        if token_count <= self.chunk_threshold:
            # Chapter fits in one request
            print(f"  Chapter {chapter_id}: {token_count} tokens fits in one chunk (threshold: {self.chunk_threshold})")
            return self.translate_text(chapter_text)
        else:
            # Chapter is too large, split into paragraphs
            print(f"  Chapter {chapter_id}: {token_count} tokens exceeds threshold ({self.chunk_threshold})")
            print(f"  Splitting into smaller chunks...")
            paragraphs = self._split_into_paragraphs(chapter_text)
            print(f"  Split into {len(paragraphs)} paragraphs")
            translated_paragraphs = []
            
            current_chunk = []
            current_tokens = 0
            chunk_num = 0
            
            for i, para in enumerate(paragraphs, 1):
                para_tokens = self.estimate_tokens(para)
                
                # If a single paragraph is too large, we need to handle it specially
                if para_tokens > self.chunk_threshold:
                    # First, flush current chunk if any
                    if current_chunk:
                        chunk_num += 1
                        chunk_text = '\n\n'.join(current_chunk)
                        print(f"  Translating chunk {chunk_num} ({current_tokens} tokens, {len(current_chunk)} paragraphs)...")
                        translated_chunk = self.translate_text(chunk_text)
                        translated_paragraphs.append(translated_chunk)
                        current_chunk = []
                        current_tokens = 0
                    
                    # Split the large paragraph by sentences
                    print(f"  Warning: Paragraph {i} is too large ({para_tokens} tokens), splitting by sentences...")
                    sentences = self._split_into_sentences(para)
                    for sentence in sentences:
                        sent_tokens = self.estimate_tokens(sentence)
                        if current_tokens + sent_tokens > self.chunk_threshold and current_chunk:
                            chunk_num += 1
                            chunk_text = '\n\n'.join(current_chunk)
                            print(f"  Translating chunk {chunk_num} ({current_tokens} tokens)...")
                            translated_chunk = self.translate_text(chunk_text)
                            translated_paragraphs.append(translated_chunk)
                            current_chunk = [sentence]
                            current_tokens = sent_tokens
                        else:
                            current_chunk.append(sentence)
                            current_tokens += sent_tokens
                # If adding this paragraph would exceed threshold, translate current chunk first
                elif current_tokens + para_tokens > self.chunk_threshold and current_chunk:
                    chunk_num += 1
                    chunk_text = '\n\n'.join(current_chunk)
                    print(f"  Translating chunk {chunk_num} ({current_tokens} tokens, {len(current_chunk)} paragraphs)...")
                    translated_chunk = self.translate_text(chunk_text)
                    translated_paragraphs.append(translated_chunk)
                    current_chunk = [para]
                    current_tokens = para_tokens
                else:
                    current_chunk.append(para)
                    current_tokens += para_tokens
            
            # Translate remaining chunk
            if current_chunk:
                chunk_num += 1
                chunk_text = '\n\n'.join(current_chunk)
                print(f"  Translating final chunk {chunk_num} ({current_tokens} tokens, {len(current_chunk)} paragraphs)...")
                translated_chunk = self.translate_text(chunk_text)
                translated_paragraphs.append(translated_chunk)
            
            print(f"  ✓ Chapter {chapter_id} translated in {chunk_num} chunks")
            return '\n\n'.join(translated_paragraphs)
    
    def _split_into_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs.
        
        Args:
            text: Text to split
            
        Returns:
            List of paragraph strings
        """
        # Split by double newlines (paragraph breaks)
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        # If no double newlines, split by single newlines
        if len(paragraphs) == 1:
            paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
        
        return paragraphs
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences for very large paragraphs.
        
        Args:
            text: Text to split
            
        Returns:
            List of sentence strings
        """
        import re
        # Split by common sentence endings (period, exclamation, question mark, Chinese punctuation)
        # Keep the punctuation with the sentence
        sentences = re.split(r'([。！？\.!\?]+)', text)
        
        # Recombine sentences with their punctuation
        result = []
        for i in range(0, len(sentences) - 1, 2):
            if i + 1 < len(sentences):
                sentence = (sentences[i] + sentences[i + 1]).strip()
                if sentence:
                    result.append(sentence)
        
        # Add last part if exists
        if len(sentences) % 2 == 1 and sentences[-1].strip():
            result.append(sentences[-1].strip())
        
        # If still only one sentence, split by commas as last resort
        if len(result) <= 1:
            parts = [p.strip() for p in text.split(',') if p.strip()]
            return parts if parts else [text]
        
        return result
    
    def save_progress(self, progress_file: str, translated_chapters: Dict[str, str]):
        """Save translation progress to a file.
        
        Args:
            progress_file: Path to progress file
            translated_chapters: Dictionary mapping chapter IDs to translated text
        """
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(translated_chapters, f, ensure_ascii=False, indent=2)
    
    def load_progress(self, progress_file: str) -> Optional[Dict[str, str]]:
        """Load translation progress from a file.
        
        Args:
            progress_file: Path to progress file
            
        Returns:
            Dictionary mapping chapter IDs to translated text, or None if file doesn't exist
        """
        if os.path.exists(progress_file):
            with open(progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None


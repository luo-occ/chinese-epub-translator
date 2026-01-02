#!/usr/bin/env python3
"""Main script for translating Chinese EPUB books to English."""
import os
import sys
import argparse
from dotenv import load_dotenv
from epub_parser import EPUBParser
from translator import Translator
from epub_builder import EPUBBuilder
from docx_builder import DOCXBuilder


def main():
    """Main entry point for the translation script."""
    parser = argparse.ArgumentParser(
        description='Translate Chinese EPUB book to English using LLM'
    )
    parser.add_argument('input_epub', help='Path to input Chinese EPUB file')
    parser.add_argument('output_file', help='Path to output file (EPUB or DOCX)')
    parser.add_argument(
        '--format',
        choices=['epub', 'docx'],
        default=None,
        help='Output format: epub or docx (auto-detected from file extension if not specified)'
    )
    parser.add_argument(
        '--progress-file',
        default='translation_progress.json',
        help='Path to progress file for resuming interrupted translations (default: translation_progress.json)'
    )
    parser.add_argument(
        '--model',
        default='qwen-mt-flash',
        help='Model name to use (default: qwen-mt-flash)'
    )
    parser.add_argument(
        '--source-lang',
        default='auto',
        help='Source language for translation (default: auto)'
    )
    parser.add_argument(
        '--target-lang',
        default='English',
        help='Target language for translation (default: English)'
    )
    parser.add_argument(
        '--test',
        action='store_true',
        help='Test mode: translate only the first chapter (useful for testing translation quality)'
    )
    parser.add_argument(
        '--clear-cache',
        action='store_true',
        help='Clear progress cache before starting translation'
    )
    
    args = parser.parse_args()
    
    # Auto-detect output format from file extension if not specified
    if args.format is None:
        if args.output_file.lower().endswith('.docx'):
            args.format = 'docx'
        else:
            args.format = 'epub'
    
    # Load environment variables from .env.local if it exists
    env_file = '.env.local'
    if os.path.exists(env_file):
        load_dotenv(env_file)
        print(f"Loaded environment variables from {env_file}")
    else:
        # Also try loading from .env as fallback
        load_dotenv('.env')
    
    # Validate input file exists
    if not os.path.exists(args.input_epub):
        print(f"Error: Input file not found: {args.input_epub}")
        sys.exit(1)
    
    # Check environment variables (support both DASHSCOPE and QWEN naming)
    api_base_url = os.getenv('QWEN_API_BASE_URL') or os.getenv('DASHSCOPE_API_BASE_URL')
    api_key = os.getenv('QWEN_API_KEY') or os.getenv('DASHSCOPE_API_KEY')
    
    # Set default base URL for DashScope if not provided
    if not api_base_url:
        api_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
        print(f"Using default DashScope API base URL: {api_base_url}")
    
    if not api_key:
        print("Error: API key not set")
        print("Please set one of these environment variables:")
        print("  - DASHSCOPE_API_KEY (for DashScope API)")
        print("  - QWEN_API_KEY (alternative name)")
        print("Or add it to your .env.local file")
        sys.exit(1)
    
    print("=" * 60)
    print("EPUB Translation Script")
    if args.test:
        print("*** TEST MODE: Translating first chapter only ***")
    print("=" * 60)
    print(f"Input file: {args.input_epub}")
    print(f"Output file: {args.output_file}")
    print(f"Output format: {args.format.upper()}")
    print(f"Model: {args.model}")
    print("=" * 60)
    
    try:
        # Step 1: Parse EPUB
        print("\n[1/4] Parsing EPUB file...")
        epub_parser = EPUBParser(args.input_epub)
        parsed_data = epub_parser.parse()
        
        chapters = parsed_data['chapters']
        print(f"Found {len(chapters)} chapters")
        print(f"Found {len(parsed_data['images'])} images")
        print(f"Found {len(parsed_data['toc'])} TOC entries")
        
        # Step 2: Initialize translator
        print("\n[2/4] Initializing translator...")
        translator = Translator(
            api_base_url, 
            api_key, 
            model=args.model,
            source_lang=args.source_lang,
            target_lang=args.target_lang,
            timeout=300.0  # 5 minutes timeout for translation requests
        )
        
        # Step 3: Translate chapters
        print("\n[3/4] Translating chapters...")
        translated_chapters = {}
        
        # Clear cache if requested
        if args.clear_cache:
            if os.path.exists(args.progress_file):
                os.remove(args.progress_file)
                print(f"Cleared progress cache: {args.progress_file}")
        
        # Try to load progress (but in test mode, we'll still translate if needed)
        if not args.test:
            progress = translator.load_progress(args.progress_file)
            if progress:
                print(f"Loaded progress from {args.progress_file}")
                translated_chapters = progress
        else:
            # In test mode, check if progress exists but don't auto-load
            if os.path.exists(args.progress_file) and not args.clear_cache:
                progress = translator.load_progress(args.progress_file)
                if progress:
                    print(f"Found existing progress file with {len(progress)} chapters")
                    translated_chapters = progress
        
        total_chapters = len(chapters)
        
        # In test mode, find the first three non-empty chapters
        if args.test:
            chapters_to_process = []
            for chapter in chapters:
                chapter_text = epub_parser.get_chapter_text(chapter)
                if chapter_text.strip():
                    chapters_to_process.append(chapter)
                    if len(chapters_to_process) >= 3:
                        break
            if chapters_to_process:
                chapter_ids = [ch['id'] for ch in chapters_to_process]
                print(f"\n*** TEST MODE: Will translate the first {len(chapters_to_process)} non-empty chapter(s) {chapter_ids} out of {total_chapters} total chapters ***\n")
            else:
                print("\n*** TEST MODE: No non-empty chapters found to translate ***\n")
        else:
            chapters_to_process = chapters
        
        for idx, chapter in enumerate(chapters_to_process, 1):
            chapter_id = chapter['id']
            chapter_title = epub_parser.get_chapter_title(chapter)
            
            # Skip if already translated
            if chapter_id in translated_chapters:
                print(f"[{idx}/{len(chapters_to_process)}] Chapter '{chapter_title}' (ID: {chapter_id}) already translated, skipping...")
                continue
            
            print(f"\n[{idx}/{len(chapters_to_process)}] Translating chapter: '{chapter_title}' (ID: {chapter_id})")
            
            # Extract text for translation
            chapter_text = epub_parser.get_chapter_text(chapter)
            
            if not chapter_text.strip():
                print(f"  Warning: Chapter '{chapter_title}' (ID: {chapter_id}) is empty, skipping...")
                translated_chapters[chapter_id] = ""
                continue
            
            print(f"  Chapter has {len(chapter_text)} characters of text to translate")
            
            # Translate
            try:
                translated_text = translator.translate_chapter(chapter_text, chapter_id)
                
                if not translated_text or not translated_text.strip():
                    print(f"  ⚠ Warning: Translation returned empty text for chapter '{chapter_title}' (ID: {chapter_id})")
                    print(f"  Original text length: {len(chapter_text)} chars")
                    translated_chapters[chapter_id] = ""
                else:
                    translated_chapters[chapter_id] = translated_text
                    print(f"  ✓ Chapter '{chapter_title}' translated successfully ({len(translated_text)} chars)")
                
                # Save progress after each chapter
                translator.save_progress(args.progress_file, translated_chapters)
                
                # In test mode, also print a preview of the translation
                if args.test and translated_text:
                    preview = translated_text[:500] + "..." if len(translated_text) > 500 else translated_text
                    print(f"\n  Translation preview (first 500 chars):")
                    print(f"  {'-' * 56}")
                    print(f"  {preview}")
                    print(f"  {'-' * 56}\n")
                
            except KeyboardInterrupt:
                # Re-raise KeyboardInterrupt so it can be caught by outer handler
                raise
            except Exception as e:
                import traceback
                print(f"  ✗ Error translating chapter '{chapter_title}' (ID: {chapter_id}): {e}")
                print(f"  Full error traceback:")
                traceback.print_exc()
                print(f"  Progress saved. You can resume later.")
                # Mark this chapter as failed (empty translation) and continue
                translated_chapters[chapter_id] = ""
                translator.save_progress(args.progress_file, translated_chapters)
                
                # In test mode, continue with other chapters to see all errors
                if args.test:
                    print(f"  Continuing with next chapter...")
                    continue
                else:
                    # In normal mode, stop on first error
                    raise
        
        # Step 4: Build output file
        print(f"\n[4/4] Building {args.format.upper()} file...")
        
        if args.test:
            num_translated = len([ch_id for ch_id in translated_chapters.keys() if translated_chapters[ch_id]])
            print(f"  Note: Only the first {num_translated} chapter(s) will be translated in the output file.")
            print("  Other chapters will remain in the original language.")
            # Debug: Print translated chapters
            print(f"  Debug: Translated chapters keys: {list(translated_chapters.keys())}")
            for ch_id, ch_text in translated_chapters.items():
                if ch_text:
                    print(f"  Debug: Chapter {ch_id} has {len(ch_text)} chars of translation")
                else:
                    print(f"  Debug: Chapter {ch_id} is empty")
        
        if args.format == 'docx':
            # Build DOCX file
            docx_builder = DOCXBuilder(parsed_data['metadata'])
            docx_builder.build(translated_chapters, parsed_data['chapters'], args.output_file)
        else:
            # Build EPUB file
            epub_builder = EPUBBuilder(
                parsed_data['book'],
                parsed_data['metadata'],
                parsed_data['images'],
                parsed_data['toc'],
                suppress_warnings=args.test  # Suppress warnings in test mode
            )
            epub_builder.build(translated_chapters, args.output_file)
        
        print("\n" + "=" * 60)
        if args.test:
            num_translated = len([ch_id for ch_id in translated_chapters.keys() if translated_chapters[ch_id]])
            print("Test translation completed!")
            print(f"Only the first {num_translated} chapter(s) were translated. Review the output to check translation quality.")
        else:
            print("Translation completed successfully!")
        print(f"Output saved to: {args.output_file}")
        print("=" * 60)
        
        # In test mode, keep the progress file for reference
        if not args.test:
            # Clean up progress file on success (only in normal mode)
            if os.path.exists(args.progress_file):
                os.remove(args.progress_file)
                print(f"Progress file {args.progress_file} cleaned up")
        else:
            print(f"\nTest mode: Progress file {args.progress_file} kept for reference.")
        
    except KeyboardInterrupt:
        print("\n\nTranslation interrupted by user.")
        print(f"Progress saved to {args.progress_file}. You can resume later by running the same command.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nError: {e}")
        print(f"Progress saved to {args.progress_file}. You can resume later by running the same command.")
        sys.exit(1)


if __name__ == '__main__':
    main()


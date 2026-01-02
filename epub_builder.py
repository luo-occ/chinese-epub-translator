"""EPUB builder for reconstructing EPUB with translated content."""
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup, NavigableString
from typing import Dict, List


class EPUBBuilder:
    """Builder for creating EPUB files with translated content."""
    
    def __init__(self, original_book, metadata: Dict, images: List, toc: List, suppress_warnings: bool = False):
        """Initialize builder with original book data.
        
        Args:
            original_book: Original ebooklib book object
            metadata: Book metadata dictionary
            images: List of image items
            toc: Table of contents
            suppress_warnings: If True, suppress warnings about missing translations
        """
        self.original_book = original_book
        self.metadata = metadata
        self.images = images
        self.toc = toc
        self.new_book = None
        self.suppress_warnings = suppress_warnings
    
    def build(self, translated_chapters: Dict[str, str], output_path: str):
        """Build EPUB file with translated content.
        
        Args:
            translated_chapters: Dictionary mapping chapter IDs to translated text
            output_path: Path for output EPUB file
        """
        self.new_book = epub.EpubBook()
        
        # Set metadata
        self._set_metadata()
        
        # Add images
        self._add_images()
        
        # Add chapters with translated content
        chapter_items = self._add_chapters(translated_chapters)
        
        # Set table of contents
        self._set_toc()
        
        # Add default NCX and Nav file
        self.new_book.add_item(epub.EpubNcx())
        self.new_book.add_item(epub.EpubNav())
        
        # Define spine (reading order)
        spine = ['nav'] + [item.get_id() for item in chapter_items]
        self.new_book.spine = spine
        
        # Write the EPUB file
        epub.write_epub(output_path, self.new_book)
        print(f"EPUB saved to: {output_path}")
        
        # Verify the written EPUB contains translated content
        try:
            import zipfile
            with zipfile.ZipFile(output_path, 'r') as zip_ref:
                # Check a few chapter files to verify translation
                file_list = zip_ref.namelist()
                chapter_files = [f for f in file_list if f.endswith('.html') or f.endswith('.xhtml')]
                if chapter_files:
                    # Check first chapter file
                    sample_file = chapter_files[0] if chapter_files else None
                    if sample_file:
                        content = zip_ref.read(sample_file).decode('utf-8', errors='ignore')
                        soup_check = BeautifulSoup(content, 'html.parser')
                        text_check = soup_check.get_text()[:300] if soup_check.get_text() else ""
                        english_in_file = sum(1 for c in text_check if ord(c) < 128 and c.isalpha())
                        chinese_in_file = sum(1 for c in text_check if '\u4e00' <= c <= '\u9fff')
                        print(f"  EPUB verification: Sample file '{sample_file}' has {english_in_file} English, {chinese_in_file} Chinese chars")
                        if english_in_file > chinese_in_file:
                            print(f"  ✓ EPUB file contains English translation")
                        else:
                            print(f"  ✗ WARNING: EPUB file may still contain mostly Chinese text")
        except Exception as e:
            print(f"  Could not verify EPUB content: {e}")
    
    def _set_metadata(self):
        """Set book metadata."""
        if self.metadata.get('title'):
            self.new_book.set_identifier(self.metadata.get('identifier', ['id123456789'])[0] if isinstance(self.metadata.get('identifier'), list) else self.metadata.get('identifier', 'id123456789'))
            self.new_book.set_title(self.metadata['title'])
        
        if self.metadata.get('author'):
            self.new_book.add_author(self.metadata['author'])
        
        if self.metadata.get('language'):
            lang = self.metadata['language']
            if isinstance(lang, list):
                lang = lang[0] if lang else 'en'
            self.new_book.set_language(lang if lang else 'en')
        else:
            self.new_book.set_language('en')
        
        if self.metadata.get('publisher'):
            self.new_book.add_metadata('DC', 'publisher', self.metadata['publisher'])
        
        if self.metadata.get('date'):
            self.new_book.add_metadata('DC', 'date', self.metadata['date'])
        
        if self.metadata.get('description'):
            self.new_book.add_metadata('DC', 'description', self.metadata['description'])
    
    def _add_images(self):
        """Add all images to the new book."""
        for img in self.images:
            self.new_book.add_item(
                epub.EpubItem(
                    uid=img['id'],
                    file_name=img['file_name'],
                    media_type=img['media_type'],
                    content=img['content']
                )
            )
    
    def _add_chapters(self, translated_chapters: Dict[str, str]) -> List:
        """Add chapters with translated content.
        
        Args:
            translated_chapters: Dictionary mapping chapter IDs to translated text
            
        Returns:
            List of chapter items
        """
        chapter_items = []
        
        # Create a mapping of item IDs to items for quick lookup
        items_by_id = {}
        for item in self.original_book.get_items():
            items_by_id[item.get_id()] = item
        
        # Get original chapters in reading order
        spine_items = [item[0] for item in self.original_book.spine]
        
        # Debug: Print available translations
        print(f"  DEBUG: Available translated chapter IDs: {list(translated_chapters.keys())}")
        print(f"  DEBUG: Spine item IDs: {spine_items[:10]}...")  # First 10
        
        for item_id in spine_items:
            original_item = items_by_id.get(item_id)
            if original_item is None or original_item.get_type() != ebooklib.ITEM_DOCUMENT:
                continue
            
            # Get translated text for this chapter
            translated_text = translated_chapters.get(item_id, '')
            
            if not translated_text or not translated_text.strip():
                # If no translation, use original content
                print(f"  WARNING: No translation found for chapter {item_id}, using original content")
                content = original_item.get_content()
            else:
                # Replace text in original HTML structure
                print(f"  ✓ Using translation for chapter {item_id} ({len(translated_text)} chars)")
                print(f"    Translation preview: {translated_text[:150]}...")
                content = self._replace_text_in_html(original_item, translated_text)
                
                # Verify replacement worked - check the actual bytes content
                if isinstance(content, bytes):
                    content_str = content.decode('utf-8', errors='ignore')
                else:
                    content_str = str(content)
                test_soup = BeautifulSoup(content_str, 'html.parser')
                test_text = test_soup.get_text()[:200] if test_soup.get_text() else ""
                print(f"    Replaced HTML preview: {test_text[:200]}...")
                
                # Check if replacement actually worked (contains English)
                english_count = sum(1 for c in test_text[:200] if ord(c) < 128 and c.isalpha())
                chinese_count = sum(1 for c in test_text[:200] if '\u4e00' <= c <= '\u9fff')
                print(f"    Content check: {english_count} English chars, {chinese_count} Chinese chars in preview")
                
                if english_count > chinese_count:
                    print(f"    ✓ Replacement successful (more English than Chinese)")
                else:
                    print(f"    ✗ WARNING: Replacement may have failed (more Chinese than English)")
            
            # Create new chapter item
            chapter_item = epub.EpubHtml(
                title=f"Chapter {item_id}",
                file_name=original_item.get_name(),
                lang='en'
            )
            # Ensure content is bytes
            if isinstance(content, str):
                content = content.encode('utf-8')
            chapter_item.content = content
            
            # Final check: verify the content was set correctly
            if hasattr(chapter_item, 'content') and chapter_item.content:
                check_content = chapter_item.content.decode('utf-8', errors='ignore')[:200] if isinstance(chapter_item.content, bytes) else str(chapter_item.content)[:200]
                check_soup = BeautifulSoup(check_content, 'html.parser')
                check_text = check_soup.get_text()[:100] if check_soup.get_text() else ""
                if any(ord(c) < 128 and c.isalpha() for c in check_text):
                    print(f"    ✓ Verified: Chapter item content contains English text")
                else:
                    print(f"    ✗ ERROR: Chapter item content does NOT contain English text!")
            
            self.new_book.add_item(chapter_item)
            chapter_items.append(chapter_item)
        
        return chapter_items
    
    def _replace_text_in_html(self, original_item, translated_text: str) -> bytes:
        """Replace text content in HTML while preserving structure.
        
        Args:
            original_item: Original chapter item
            translated_text: Translated text content
            
        Returns:
            HTML content as bytes
        """
        original_content = original_item.get_content()
        soup = BeautifulSoup(original_content, 'html.parser')
        
        # Get the body element
        body = soup.find('body')
        if not body:
            body = soup.find('html')
        if not body:
            # If no body/html, create a simple structure
            body = soup.new_tag('body')
            soup.append(body)
        
        # Split translated text into paragraphs
        translated_paragraphs = [p.strip() for p in translated_text.split('\n\n') if p.strip()]
        if not translated_paragraphs:
            translated_paragraphs = [p.strip() for p in translated_text.split('\n') if p.strip()]
        
        # Strategy: Replace all text nodes in the body with translated text
        # First, find all block-level elements that contain text
        all_elements = body.find_all(['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'td', 'th'], recursive=True)
        
        # Filter to only elements that have actual visible text content
        elements_with_text = []
        for element in all_elements:
            full_text = element.get_text(strip=True)
            if full_text and len(full_text.strip()) > 0:
                elements_with_text.append(element)
        
        print(f"    Found {len(elements_with_text)} text elements, {len(translated_paragraphs)} translated paragraphs")
        
        # Replace text in elements - clear all children and set new text
        para_index = 0
        replaced_count = 0
        for element in elements_with_text:
            if para_index >= len(translated_paragraphs):
                break
                
            # Clear ALL content (including nested elements) and set the translated text
            element.clear()
            # Use NavigableString to properly set text content
            from bs4 import NavigableString
            element.append(NavigableString(translated_paragraphs[para_index]))
            para_index += 1
            replaced_count += 1
        
        print(f"    Replaced {replaced_count} elements with translated text")
        
        # If there are remaining paragraphs, add them as new <p> tags at the end of body
        if para_index < len(translated_paragraphs):
            print(f"    Adding {len(translated_paragraphs) - para_index} remaining paragraphs")
            for remaining_para in translated_paragraphs[para_index:]:
                new_p = soup.new_tag('p')
                new_p.append(NavigableString(remaining_para))
                body.append(new_p)
        
        # Final verification: check if English text is present in the result
        final_text = soup.get_text()
        english_chars = sum(1 for c in final_text[:1000] if ord(c) < 128 and c.isalpha())
        chinese_chars = sum(1 for c in final_text[:1000] if '\u4e00' <= c <= '\u9fff')
        print(f"    Final verification: {english_chars} English chars, {chinese_chars} Chinese chars in first 1000 chars")
        
        return str(soup).encode('utf-8')
    
    def _set_toc(self):
        """Set table of contents."""
        if not self.toc:
            return
        
        # Build TOC structure - ebooklib uses tuples: (Section, [sub_items])
        toc_items = []
        for toc_entry in self.toc:
            # Try to find corresponding chapter
            chapter_item = None
            if toc_entry.get('href'):
                # Find chapter by href
                for item in self.new_book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        if toc_entry['href'] in item.get_name() or item.get_name() in toc_entry['href']:
                            chapter_item = item
                            break
            
            if chapter_item:
                # Create Section with chapter item
                section = epub.Section(toc_entry['title'])
                # TOC structure is a tuple: (Section, [sub_items])
                toc_items.append((section, [chapter_item]))
        
        if toc_items:
            self.new_book.toc = tuple(toc_items)


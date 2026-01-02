"""EPUB parser module for extracting content, metadata, and structure."""
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
from typing import List, Dict, Tuple, Optional
import os


class EPUBParser:
    """Parser for extracting content and structure from EPUB files."""
    
    def __init__(self, epub_path: str):
        """Initialize parser with EPUB file path.
        
        Args:
            epub_path: Path to the input EPUB file
        """
        self.epub_path = epub_path
        self.book = None
        self.chapters = []
        self.metadata = {}
        self.images = []
        self.toc = []
        
    def parse(self) -> Dict:
        """Parse the EPUB file and extract all relevant information.
        
        Returns:
            Dictionary containing parsed data:
            - chapters: List of chapter dictionaries with content and metadata
            - metadata: Book metadata
            - images: List of image items
            - toc: Table of contents
        """
        self.book = epub.read_epub(self.epub_path)
        
        # Extract metadata
        self._extract_metadata()
        
        # Extract images
        self._extract_images()
        
        # Extract TOC
        self._extract_toc()
        
        # Extract chapters
        self._extract_chapters()
        
        return {
            'chapters': self.chapters,
            'metadata': self.metadata,
            'images': self.images,
            'toc': self.toc,
            'book': self.book  # Keep reference for later use
        }
    
    def _extract_metadata(self):
        """Extract book metadata."""
        self.metadata = {
            'title': self.book.get_metadata('DC', 'title'),
            'author': self.book.get_metadata('DC', 'creator'),
            'language': self.book.get_metadata('DC', 'language'),
            'publisher': self.book.get_metadata('DC', 'publisher'),
            'date': self.book.get_metadata('DC', 'date'),
            'description': self.book.get_metadata('DC', 'description'),
            'identifier': self.book.get_metadata('DC', 'identifier'),
        }
        # Clean up metadata (remove lists, get first item)
        for key, value in self.metadata.items():
            if value and isinstance(value, list) and len(value) > 0:
                self.metadata[key] = value[0][0] if isinstance(value[0], tuple) else value[0]
            elif value and isinstance(value, tuple):
                self.metadata[key] = value[0]
    
    def _extract_images(self):
        """Extract all images from the EPUB."""
        self.images = []
        for item in self.book.get_items():
            if item.get_type() == ebooklib.ITEM_IMAGE:
                # Get media type - handle different ebooklib versions
                media_type = None
                if hasattr(item, 'get_media_type'):
                    media_type = item.get_media_type()
                elif hasattr(item, 'media_type'):
                    media_type = item.media_type
                else:
                    # Try to infer from file extension
                    file_name = item.get_name()
                    if file_name:
                        ext = file_name.lower().split('.')[-1] if '.' in file_name else ''
                        media_type_map = {
                            'jpg': 'image/jpeg',
                            'jpeg': 'image/jpeg',
                            'png': 'image/png',
                            'gif': 'image/gif',
                            'svg': 'image/svg+xml',
                            'webp': 'image/webp'
                        }
                        media_type = media_type_map.get(ext, 'image/jpeg')
                
                self.images.append({
                    'id': item.get_id(),
                    'content': item.get_content(),
                    'media_type': media_type or 'image/jpeg',  # Default fallback
                    'file_name': item.get_name()
                })
    
    def _extract_toc(self):
        """Extract table of contents."""
        self.toc = []
        def _extract_toc_recursive(toc_items, level=0):
            for item in toc_items:
                if isinstance(item, tuple):
                    section, sub_items = item
                    self.toc.append({
                        'title': section.title if hasattr(section, 'title') else str(section),
                        'href': section.href if hasattr(section, 'href') else None,
                        'level': level
                    })
                    if sub_items:
                        _extract_toc_recursive(sub_items, level + 1)
        
        if self.book.toc:
            _extract_toc_recursive(self.book.toc)
    
    def _extract_chapters(self):
        """Extract all chapters with their content."""
        self.chapters = []
        
        # Create a mapping of item IDs to items for quick lookup
        items_by_id = {}
        for item in self.book.get_items():
            items_by_id[item.get_id()] = item
        
        # Get all items in reading order
        spine_items = [item[0] for item in self.book.spine]
        
        for item_id in spine_items:
            item = items_by_id.get(item_id)
            if item is None:
                continue
                
            # Only process HTML/XHTML content
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content()
                soup = BeautifulSoup(content, 'html.parser')
                
                # Extract text content while preserving structure
                chapter_data = {
                    'id': item.get_id(),
                    'file_name': item.get_name(),
                    'content': content.decode('utf-8') if isinstance(content, bytes) else content,
                    'soup': soup,  # Keep soup for later manipulation
                    'html_content': str(soup)  # Original HTML
                }
                
                self.chapters.append(chapter_data)
    
    def get_chapter_text(self, chapter: Dict) -> str:
        """Extract plain text from a chapter for translation.
        
        Args:
            chapter: Chapter dictionary from parsed chapters
            
        Returns:
            Plain text content of the chapter
        """
        if 'soup' in chapter:
            # Get text while preserving paragraph structure
            text_parts = []
            for element in chapter['soup'].find_all(['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'td', 'th']):
                text = element.get_text(strip=True)
                if text:
                    text_parts.append(text)
            return '\n\n'.join(text_parts)
        else:
            # Fallback: extract from HTML content
            soup = BeautifulSoup(chapter.get('content', ''), 'html.parser')
            return soup.get_text(separator='\n\n', strip=True)
    
    def get_chapter_title(self, chapter: Dict) -> str:
        """Extract chapter title from HTML content.
        
        Args:
            chapter: Chapter dictionary from parsed chapters
            
        Returns:
            Chapter title string
        """
        if 'soup' in chapter:
            soup = chapter['soup']
        else:
            soup = BeautifulSoup(chapter.get('content', ''), 'html.parser')
        
        # Try to find title in order of preference
        # 1. Look for h1 tag (most common for chapter titles)
        h1 = soup.find('h1')
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)
        
        # 2. Look for h2 tag
        h2 = soup.find('h2')
        if h2 and h2.get_text(strip=True):
            return h2.get_text(strip=True)
        
        # 3. Look for title tag
        title = soup.find('title')
        if title and title.get_text(strip=True):
            return title.get_text(strip=True)
        
        # 4. Look for any heading tag
        for tag in ['h3', 'h4', 'h5', 'h6']:
            heading = soup.find(tag)
            if heading and heading.get_text(strip=True):
                return heading.get_text(strip=True)
        
        # 5. Fallback to file name
        file_name = chapter.get('file_name', chapter.get('id', 'Unknown'))
        # Clean up file name
        title = file_name.replace('.xhtml', '').replace('.html', '').replace('_', ' ').replace('-', ' ')
        return title.strip().title()


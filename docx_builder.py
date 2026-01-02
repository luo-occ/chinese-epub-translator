"""DOCX builder for outputting translated content to Word document."""
from docx import Document
from docx.shared import Pt
from typing import Dict, List
from bs4 import BeautifulSoup


class DOCXBuilder:
    """Builder for creating DOCX files with translated content."""
    
    def __init__(self, metadata: Dict):
        """Initialize builder with metadata.
        
        Args:
            metadata: Book metadata dictionary
        """
        self.metadata = metadata
        self.doc = None
    
    def build(self, translated_chapters: Dict[str, str], chapter_info: List[Dict], output_path: str):
        """Build DOCX file with translated content.
        
        Args:
            translated_chapters: Dictionary mapping chapter IDs to translated text
            chapter_info: List of chapter dictionaries with metadata
            output_path: Path for output DOCX file
        """
        self.doc = Document()
        
        # Set document properties
        self._set_metadata()
        
        # Add chapters
        self._add_chapters(translated_chapters, chapter_info)
        
        # Save the document
        self.doc.save(output_path)
        print(f"DOCX saved to: {output_path}")
    
    def _set_metadata(self):
        """Set document metadata."""
        if self.metadata.get('title'):
            self.doc.core_properties.title = self.metadata['title']
        
        if self.metadata.get('author'):
            self.doc.core_properties.author = self.metadata['author']
    
    def _extract_chapter_title(self, chapter: Dict) -> str:
        """Extract chapter title from HTML content.
        
        Args:
            chapter: Chapter dictionary with HTML content
            
        Returns:
            Chapter title string
        """
        # Use the soup if available, otherwise parse content
        if 'soup' in chapter:
            soup = chapter['soup']
        else:
            content = chapter.get('content', '')
            soup = BeautifulSoup(content, 'html.parser')
        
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
    
    def _add_chapters(self, translated_chapters: Dict[str, str], chapter_info: List[Dict]):
        """Add chapters with translated content.
        
        Args:
            translated_chapters: Dictionary mapping chapter IDs to translated text
            chapter_info: List of chapter dictionaries with metadata
        """
        # Add title page
        title = self.metadata.get('title', 'Translated Book')
        title_para = self.doc.add_heading(title, level=0)
        title_para.alignment = 1  # Center alignment
        
        if self.metadata.get('author'):
            author_para = self.doc.add_paragraph(f"By {self.metadata['author']}")
            author_para.alignment = 1  # Center alignment
        
        self.doc.add_page_break()
        
        # Add translated chapters
        for chapter in chapter_info:
            chapter_id = chapter['id']
            translated_text = translated_chapters.get(chapter_id, '')
            
            # Extract chapter title from HTML
            chapter_title = self._extract_chapter_title(chapter)
            
            if translated_text and translated_text.strip():
                # Add chapter heading with actual title
                heading = self.doc.add_heading(chapter_title, level=1)
                
                # Add translated content
                paragraphs = translated_text.split('\n\n')
                for para_text in paragraphs:
                    if para_text.strip():
                        para = self.doc.add_paragraph(para_text.strip())
                        para.style.font.size = Pt(11)
                
                self.doc.add_page_break()
            else:
                # Add note for untranslated chapters
                heading = self.doc.add_heading(f"{chapter_title} (Not Translated)", level=1)
                note = self.doc.add_paragraph(f"This chapter was not translated. Chapter ID: {chapter_id}")
                note.italic = True
                self.doc.add_page_break()


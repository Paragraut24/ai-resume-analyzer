import os
import PyPDF2
import docx
from werkzeug.utils import secure_filename
import logging

class FileProcessor:
    def __init__(self):
        self.allowed_extensions = {'pdf', 'doc', 'docx'}
        self.max_file_size = 16 * 1024 * 1024  # 16MB
        
    def allowed_file(self, filename):
        """Check if file has allowed extension"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in self.allowed_extensions
    
    def validate_file(self, file):
        """Validate uploaded file"""
        if not file or file.filename == '':
            return False, "No file selected"
        
        if not self.allowed_file(file.filename):
            return False, "Invalid file format. Only PDF, DOC, and DOCX files are supported"
        
        # Check file size (Note: This requires file to be saved first in Flask)
        return True, "Valid file"
    
    def extract_text(self, file_path):
        """Extract text from uploaded file based on file type"""
        try:
            filename = file_path.lower()
            
            if filename.endswith('.pdf'):
                return self._extract_pdf_text(file_path)
            elif filename.endswith(('.doc', '.docx')):
                return self._extract_docx_text(file_path)
            else:
                raise ValueError("Unsupported file format")
                
        except Exception as e:
            logging.error(f"Error extracting text from {file_path}: {str(e)}")
            return None
    
    def _extract_pdf_text(self, file_path):
        """Extract text from PDF file with comprehensive error handling"""
        text = ""
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                # Check if PDF is encrypted
                if pdf_reader.is_encrypted:
                    try:
                        # Try to decrypt with empty password
                        pdf_reader.decrypt("")
                    except:
                        raise ValueError("PDF is password-protected and cannot be processed")
                
                # Extract text from all pages
                for page_num, page in enumerate(pdf_reader.pages):
                    try:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                        else:
                            logging.warning(f"No text found on page {page_num + 1}")
                    except Exception as e:
                        logging.error(f"Error extracting text from page {page_num + 1}: {str(e)}")
                        continue
                        
        except FileNotFoundError:
            raise ValueError("File not found")
        except Exception as e:
            logging.error(f"Error reading PDF: {str(e)}")
            raise ValueError(f"Failed to read PDF file: {str(e)}")
            
        if not text.strip():
            raise ValueError("No readable text found in PDF. The file might be image-based or corrupted.")
            
        return text.strip()
    
    def _extract_docx_text(self, file_path):
        """Extract text from DOCX/DOC file with comprehensive error handling"""
        text = ""
        try:
            doc = docx.Document(file_path)
            
            # Extract text from paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text += paragraph.text + "\n"
            
            # Extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text += " | ".join(row_text) + "\n"
            
            # Extract text from headers and footers
            for section in doc.sections:
                # Header
                if section.header:
                    for paragraph in section.header.paragraphs:
                        if paragraph.text.strip():
                            text += paragraph.text + "\n"
                
                # Footer
                if section.footer:
                    for paragraph in section.footer.paragraphs:
                        if paragraph.text.strip():
                            text += paragraph.text + "\n"
                    
        except FileNotFoundError:
            raise ValueError("File not found")
        except Exception as e:
            logging.error(f"Error reading DOCX: {str(e)}")
            raise ValueError(f"Failed to read DOCX file: {str(e)}")
            
        if not text.strip():
            raise ValueError("No readable text found in document. The file might be empty or corrupted.")
            
        return text.strip()
    
    def clean_text(self, text):
        """Clean and normalize extracted text"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        import re
        text = re.sub(r'\n\s*\n', '\n\n', text)  # Normalize line breaks
        text = re.sub(r'[ \t]+', ' ', text)      # Normalize spaces
        
        return text.strip()
    
    def get_text_stats(self, text):
        """Get statistics about extracted text"""
        if not text:
            return {"word_count": 0, "char_count": 0, "line_count": 0}
        
        words = len(text.split())
        chars = len(text)
        lines = len(text.split('\n'))
        
        return {
            "word_count": words,
            "char_count": chars,
            "line_count": lines
        }

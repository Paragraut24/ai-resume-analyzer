from flask import Flask, render_template, request, jsonify, Response
import os
import json
import asyncio
from werkzeug.utils import secure_filename
from openai import OpenAI
import PyPDF2
import docx
from datetime import datetime
import uuid
import threading
import time

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Initialize OpenAI
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[24].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(file_content):
    """Enhanced PDF extraction with better error handling"""
    try:
        import io
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        return None

def extract_text_from_docx(file_content):
    """Enhanced DOCX extraction"""
    try:
        import io
        docx_file = io.BytesIO(file_content)
        doc = docx.Document(docx_file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text.strip()
    except Exception as e:
        return None

def stream_ai_analysis(resume_text, session_id):
    """Stream AI analysis results in real-time"""
    
    enhanced_prompt = f"""
    You are an elite HR consultant and ATS expert. Analyze this resume with the precision of a Fortune 500 recruiter.

    Resume Text:
    {resume_text}

    Provide analysis in this EXACT JSON format (ensure valid JSON):
    {{
        "overall_score": <integer 0-100>,
        "ats_score": <integer 0-100>,
        "strengths": ["strength 1", "strength 2", "strength 3", "strength 4"],
        "weaknesses": ["weakness 1", "weakness 2", "weakness 3", "weakness 4"],
        "missing_sections": ["section 1", "section 2", "section 3"],
        "keyword_analysis": "Detailed analysis of keyword optimization and industry-specific terms",
        "formatting_feedback": "Comprehensive feedback on structure, formatting, and visual appeal",
        "specific_recommendations": [
            "Actionable recommendation 1",
            "Actionable recommendation 2", 
            "Actionable recommendation 3",
            "Actionable recommendation 4",
            "Actionable recommendation 5",
            "Actionable recommendation 6"
        ],
        "industry_alignment": "Analysis of how well this resume aligns with tech industry standards",
        "salary_estimate": "Expected salary range based on experience and skills presented",
        "interview_readiness": "Assessment of interview readiness based on resume content",
        "summary": "Professional 2-3 sentence overall assessment"
    }}

    Focus on:
    - ATS optimization and keyword density
    - Quantifiable achievements and impact statements  
    - Technical skills relevance and market demand
    - Leadership and soft skills demonstration
    - Career progression and growth potential
    - Industry best practices and current trends
    """

    try:
        stream = client.chat.completions.create(
            model="gpt-4o-mini",  # Faster and cheaper
            messages=[
                {"role": "system", "content": "You are an expert resume analyst providing detailed, actionable feedback in valid JSON format."},
                {"role": "user", "content": enhanced_prompt}
            ],
            max_tokens=2000,
            temperature=0.3,
            stream=True
        )
        
        full_response = ""
        for chunk in stream:
            if chunk.choices.delta.content:
                content = chunk.choices.delta.content
                full_response += content
                # Send chunk to frontend
                yield f"data: {json.dumps({'chunk': content, 'session_id': session_id})}\n\n"
        
        # Send completion signal
        try:
            analysis = json.loads(full_response)
            yield f"data: {json.dumps({'complete': True, 'analysis': analysis, 'session_id': session_id})}\n\n"
        except json.JSONDecodeError:
            yield f"data: {json.dumps({'error': 'Failed to parse AI response', 'session_id': session_id})}\n\n"
            
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e), 'session_id': session_id})}\n\n"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file format'}), 400
    
    try:
        file_content = file.read()
        filename = secure_filename(file.filename)
        
        # Extract text based on file type
        if filename.lower().endswith('.pdf'):
            resume_text = extract_text_from_pdf(file_content)
        elif filename.lower().endswith(('.docx', '.doc')):
            resume_text = extract_text_from_docx(file_content)
        else:
            return jsonify({'error': 'Unsupported file format'}), 400
        
        if not resume_text or len(resume_text.strip()) < 100:
            return jsonify({'error': 'Could not extract sufficient text from file'}), 400
        
        # Generate session ID for streaming
        session_id = str(uuid.uuid4())
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'filename': filename,
            'text_length': len(resume_text)
        })
        
    except Exception as e:
        return jsonify({'error': f'File processing failed: {str(e)}'}), 500

@app.route('/analyze/<session_id>')
def analyze(session_id):
    """Stream analysis results"""
    resume_text = request.args.get('text', '')
    if not resume_text:
        return jsonify({'error': 'No resume text provided'}), 400
    
    def generate():
        yield "data: {\"status\": \"Starting analysis...\"}\n\n"
        for chunk in stream_ai_analysis(resume_text, session_id):
            yield chunk
    
    return Response(generate(), mimetype='text/plain')

@app.route('/results')
def results():
    return render_template('results.html')

if __name__ == '__main__':
    app.run(debug=True)

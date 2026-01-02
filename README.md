# EPUB Chinese to English Translation Script

A fully functional Python script that translates Chinese EPUB books to English using the qwen-mt-flash translation-optimized LLM model via DashScope API (or any OpenAI-compatible API). The script handles large books with adaptive chunking, preserves EPUB structure (images, metadata, TOC, formatting), and outputs translated content in either DOCX or EPUB format.

**Note:** For best results and reliability, we recommend outputting to **DOCX format**. While EPUB output is supported, it may occasionally fail due to EPUB structure complexity. DOCX format provides a more stable and reliable output for reviewing translated content.

## Features

- **Fully Functional Translation**: Successfully translates Chinese EPUB books to English with high quality
- **Multiple Output Formats**: Supports both DOCX (recommended) and EPUB output formats
- **Adaptive Chunking**: Automatically determines optimal chunk size based on content length and model limits (4,000 tokens for MT models, 950,000 for standard models)
- **Structure Preservation**: Maintains images, metadata, table of contents, and formatting
- **Error Handling**: Retry logic for API failures, resume capability for interrupted translations
- **Progress Tracking**: Logs translation progress, saves intermediate results
- **Token Management**: Estimates token usage and splits content accordingly
- **Chapter Title Extraction**: Automatically extracts and displays proper chapter titles instead of IDs

## Requirements

- Python 3.7 or higher
- Internet connection for API access

## Installation

1. Clone or download this repository

2. Create and activate a virtual environment (recommended):

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

**Note:** Using a virtual environment keeps the project dependencies isolated from your system Python packages. Always activate the virtual environment before running the script.

## Configuration

You can configure the API settings in one of two ways:

### Option 1: Using `.env.local` file (Recommended)

Create a `.env.local` file in the project directory with the following content:

```bash
# For DashScope API (default)
DASHSCOPE_API_KEY=your-api-key

# Or use alternative names
# QWEN_API_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
# QWEN_API_KEY=your-api-key
```

For DashScope API, you only need to set `DASHSCOPE_API_KEY`. The script will automatically use the default DashScope base URL (`https://dashscope.aliyuncs.com/compatible-mode/v1`).

If you're using a different API provider, you can set both `QWEN_API_BASE_URL` and `QWEN_API_KEY`.

**Note:** Add `.env.local` to your `.gitignore` file to keep your API key secure.

### Option 2: Using environment variables

Set the following environment variables before running the script:

```bash
# For DashScope API (recommended)
export DASHSCOPE_API_KEY="your-api-key"

# Or for custom API endpoint
export QWEN_API_BASE_URL="https://api.example.com/v1"
export QWEN_API_KEY="your-api-key"
```

The script will first try to load from `.env.local`, then fall back to `.env`, and finally check system environment variables. Environment variables take precedence over `.env.local` if both are set.

## Usage

### Output to DOCX (Recommended)

For best results and reliability, output to DOCX format:

```bash
python translate_epub.py input.epub output.docx
```

Or explicitly specify the format:

```bash
python translate_epub.py input.epub output.docx --format docx
```

### Output to EPUB

EPUB output is supported but may occasionally fail due to EPUB structure complexity:

```bash
python translate_epub.py input.epub output.epub
```

Or explicitly specify the format:

```bash
python translate_epub.py input.epub output.epub --format epub
```

### Additional Options

With custom progress file:

```bash
python translate_epub.py input.epub output.docx --progress-file my_progress.json
```

With custom model:

```bash
python translate_epub.py input.epub output.docx --model qwen-mt-flash
```

With custom source/target languages:

```bash
python translate_epub.py input.epub output.docx --source-lang auto --target-lang English
```

Test mode (translate only the first 3 chapters):

```bash
python translate_epub.py input.epub output.docx --test
```

Clear progress cache:

```bash
python translate_epub.py input.epub output.docx --clear-cache
```

### Command-line Arguments

- `input_epub`: Path to the input Chinese EPUB file (required)
- `output_file`: Path to the output file (required, can be `.epub` or `.docx`)
- `--format`: Output format: `epub` or `docx` (auto-detected from file extension if not specified)
- `--progress-file`: Path to progress file for resuming interrupted translations (default: `translation_progress.json`)
- `--model`: Model name to use (default: `qwen-mt-flash`)
- `--source-lang`: Source language for translation (default: `auto`)
- `--target-lang`: Target language for translation (default: `English`)
- `--test`: Test mode - translate only the first 3 non-empty chapters (useful for testing translation quality before processing the entire book)
- `--clear-cache`: Clear progress cache before starting translation

## How It Works

1. **Parse EPUB**: Extracts chapters, metadata, images, and table of contents from the input EPUB
2. **Translate**: Uses adaptive chunking to translate content:
   - For MT models (qwen-mt-flash): Chapters larger than 4,000 tokens are split into smaller chunks
   - For standard models: Chapters larger than 950,000 tokens are split into paragraphs
   - Large paragraphs are further split by sentences if needed
3. **Rebuild**: Reconstructs the output file (DOCX or EPUB) with translated content while preserving structure
4. **Output**: Saves the translated file to the specified output path

## Resuming Interrupted Translations

If the translation is interrupted (e.g., by Ctrl+C or an error), the script saves progress to a JSON file. Simply run the same command again, and it will automatically resume from where it left off, skipping already-translated chapters.

## Error Handling

The script includes:
- Automatic retry logic for API failures (with exponential backoff)
- Progress saving after each chapter
- Resume capability for interrupted translations
- Input validation

## Limitations

- **EPUB Output**: EPUB format output may occasionally fail due to EPUB structure complexity. For best results, use DOCX format output.
- **Formatting**: The script preserves HTML structure but may not perfectly match all formatting nuances
- **Translation Time**: Very large books may take a significant amount of time to translate
- **API Limits**: API rate limits may affect translation speed
- **Token Limits**: MT models (qwen-mt-flash) have stricter token limits (~4,000 tokens per request) compared to standard models

## Troubleshooting

### "API key not set"

Make sure you've configured the API settings using one of these methods:

1. Create a `.env.local` file with:
   ```
   DASHSCOPE_API_KEY=your-api-key
   ```
   (For DashScope API, this is all you need)

2. Or set environment variables:
   ```bash
   export DASHSCOPE_API_KEY="your-api-key"
   ```
   
   For custom API endpoints:
   ```bash
   export QWEN_API_BASE_URL="https://api.example.com/v1"
   export QWEN_API_KEY="your-api-key"
   ```

### Translation fails with API errors

- Check your API endpoint URL and key
- Verify your API quota/rate limits
- Check your internet connection
- The script will retry automatically, but persistent failures may indicate API issues

### Output EPUB has formatting issues or fails

If EPUB output fails or has formatting issues:

1. **Use DOCX format instead**: DOCX output is more reliable and easier to inspect:
   ```bash
   python translate_epub.py input.epub output.docx --format docx
   ```

2. **Check chapter titles**: The script now extracts proper chapter titles from HTML. If titles still show as IDs, the EPUB may not have proper heading tags.

3. **EPUB structure complexity**: EPUB files have complex internal structure. If translation succeeds but EPUB output fails, the DOCX format will still contain all translated content and can be reviewed easily.

### Translation fails with "Parameter limit exceeded"

This error occurs when a chapter exceeds the model's token limit. The script automatically handles this by:
- Splitting large chapters into smaller chunks
- Splitting oversized paragraphs by sentences
- Using appropriate token limits for MT models (4,000 tokens) vs standard models (950,000 tokens)

If you still see this error, try:
- Using a model with higher token limits
- Checking that the chunking logic is working correctly (check logs for "Splitting into smaller chunks" messages)

## License

This script is provided as-is for personal use.


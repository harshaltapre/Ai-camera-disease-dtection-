# Gemini API Setup Instructions

## How to Get a Gemini API Key

1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the API key

## How to Configure the API Key

### Option 1: Using Environment Variable (Recommended)

1. Create a `.env` file in the `server/` directory (already gitignored)
2. Add this line:
   ```
   GEMINI_API_KEY=your_actual_api_key_here
   ```

### Option 2: Temporary Configuration (For Testing)

Edit `server/config.py` line 37:
```python
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "your_actual_api_key_here")
```

Replace `your_actual_api_key_here` with your actual API key.

## Security Note

**Never commit the API key to GitHub!** The `.env` file is already in `.gitignore` to prevent this.

## Model Configuration

The default model is `gemini-pro-vision`. You can change this in `server/config.py` line 38:
```python
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-pro-vision")
```

## Testing

After configuration, restart the server and test with an ESP32 image upload. The analysis result will include:
- MobileNet prediction (fast, local-style inference on server)
- Gemini analysis (detailed AI explanation with symptoms and precautions)

# MLS vs CAMA Property Data Comparison Tool

A comprehensive tool for comparing Multiple Listing Service (MLS) data against Computer Assisted Mass Appraisal (CAMA) system data for property assessment validation.

## 🎯 Features

- **Automated MLS Data Scraping**: Logs into MLS Matrix and exports fresh data
- **Comprehensive Data Comparison**: Compares property attributes across systems
- **Advanced Matching Logic**: 
  - 1-to-1 field comparisons
  - Sum-based comparisons (multiple CAMA fields)
  - Categorical comparisons (text-to-numeric mappings)
- **Detailed Reporting**: Generates 4 Excel reports with clickable hyperlinks
  - Missing in CAMA
  - Missing in MLS
  - Value Mismatches
  - Perfect Matches

## 📋 Requirements

- Python 3.8+
- Chrome browser (for web scraping)
- MLS Matrix account credentials
- CAMA data export file

## 🚀 Installation

### Option 1: Local Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/mls-cama-comparison.git
cd mls-cama-comparison

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Option 2: Streamlit Cloud Deployment

1. Fork this repository to your GitHub account
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Deploy your forked repository
4. Add your credentials in Streamlit secrets (see Configuration below)

## ⚙️ Configuration

### For Streamlit Deployment

Create a `.streamlit/secrets.toml` file (for local testing) or add secrets in Streamlit Cloud dashboard:

```toml
[mls]
username = "your_mls_username"
password = "your_mls_password"

[cama]
window_id = "your_iasworld_window_id"
```

**⚠️ IMPORTANT**: Never commit credentials to GitHub! The `.gitignore` file excludes `secrets.toml` for security.

### Getting Your WindowId

1. Go to https://iasworld.starkcountyohio.gov/iasworld/
2. Log in and search for any property
3. Copy the `windowId` value from the URL
   - Example: `...windowId=638981240146803746&...`

## 📊 Usage

### Streamlit App

```bash
streamlit run streamlit_app.py
```

Then:
1. Upload your CAMA data file (Excel)
2. Upload your MLS data file (CSV or Excel)
3. Configure comparison settings
4. Click "Run Comparison"
5. Download generated reports

### Command Line (Full Automation)

```bash
python mls_scraper_and_comparison.py
```

This will:
1. Prompt for MLS credentials
2. Scrape fresh data from MLS Matrix
3. Compare with CAMA data
4. Generate reports automatically

## 📁 File Structure

```
mls-cama-comparison/
├── streamlit_app.py              # Streamlit web interface
├── mls_scraper_and_comparison.py # Full automation script
├── requirements.txt              # Python dependencies
├── .gitignore                    # Git ignore rules
├── README.md                     # This file
└── .streamlit/
    └── secrets.toml              # Credentials (local only)
```

## 🔧 Customization

### Adding Comparison Fields

Edit the configuration section in the script:

```python
COLUMNS_TO_COMPARE = [
    {'mls_col': 'Above Grade Finished Area', 'cama_col': 'SFLA'},
    {'mls_col': 'Bedrooms Total', 'cama_col': 'RMBED'},
    # Add more field mappings here
]
```

### Adjusting Tolerance

```python
NUMERIC_TOLERANCE = 0.01  # Adjust as needed
SKIP_ZERO_VALUES = True   # True to skip zero comparisons
```

## 🐛 Troubleshooting

### Selenium Issues on Streamlit Cloud

**Note**: Streamlit Cloud has limited support for browser automation. For production use:

1. **Option A**: Run the scraper locally and upload the CSV to Streamlit
2. **Option B**: Use the Streamlit app for comparison only (manual file uploads)
3. **Option C**: Deploy on a platform that supports Selenium (Heroku, AWS, etc.)

### Common Issues

- **"Module not found"**: Run `pip install -r requirements.txt`
- **"Chrome driver not found"**: Install Chrome browser
- **"Login failed"**: Verify MLS credentials
- **"File not found"**: Check file paths in configuration

## 📝 Data Privacy

- **Never commit credentials** to version control
- **Exclude data files** from Git (already in `.gitignore`)
- Use **Streamlit secrets** for sensitive information
- Review generated reports before sharing

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 👤 Author

**Jason** - Stark County Auditor's Office
- Property Assessment Data Manager
- Licensed Real Estate Agent

## 🙏 Acknowledgments

- Stark County Auditor's Office
- MLS Matrix platform
- iasWorld CAMA system

## 📞 Support

For issues or questions:
- Open a GitHub issue
- Contact your system administrator
- Review the troubleshooting section above

---

**⚠️ Disclaimer**: This tool is for internal property assessment validation purposes. Ensure compliance with data privacy regulations and organizational policies when using property data.

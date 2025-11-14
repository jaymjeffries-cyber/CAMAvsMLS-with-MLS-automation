"""
Combined MLS Matrix Scraper + CAMA Comparison Tool
===================================================
This script performs end-to-end automation:
1. Logs into MLS Matrix and exports fresh data
2. Processes the downloaded CSV file
3. Compares MLS data with CAMA data
4. Generates comprehensive discrepancy reports

Author: Combined workflow for property assessment data validation
"""

# ============================================================================
# PART 1: WEB SCRAPER SETUP
# ============================================================================

# Install required packages (for Google Colab)
# %pip install -q google-colab-selenium openpyxl

import google_colab_selenium as gs
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.select import Select
from selenium.webdriver.common.action_chains import ActionChains
import time
import pandas as pd
import numpy as np
import os
import glob
from datetime import datetime

# ============================================================================
# CONFIGURATION
# ============================================================================

# CAMA Data Configuration
CAMA_DATA_PATH = '/CAMA_OCT_31.xls'  # Update this path as needed

# Column Mappings
UNIQUE_ID_COLUMN = {'mls_col': 'Parcel Number', 'cama_col': 'PARID'}

COLUMNS_TO_COMPARE = [
    {'mls_col': 'Above Grade Finished Area', 'cama_col': 'SFLA'},
    {'mls_col': 'Bedrooms Total', 'cama_col': 'RMBED'},
    {'mls_col': 'Bathrooms Full', 'cama_col': 'FIXBATH'},
    {'mls_col': 'Bathrooms Half', 'cama_col': 'FIXHALF'},
]

COLUMNS_TO_COMPARE_SUM = [
    {'mls_col': 'Below Grade Finished Area', 'cama_cols': ['RECROMAREA', 'FINBSMTAREA', 'UFEATAREA']}
]

COLUMNS_TO_COMPARE_CATEGORICAL = [
    {
        'mls_col': 'Cooling',
        'cama_col': 'HEAT',
        'mls_check_contains': 'Central Air',
        'cama_expected_if_true': 1,
        'cama_expected_if_false': 0,
        'case_sensitive': False
    }
]

# Comparison Settings
NUMERIC_TOLERANCE = 0.01
SKIP_ZERO_VALUES = True

# Address columns for Zillow links
ADDRESS_COLUMNS = {
    'address': 'Address',
    'city': 'City',
    'state': 'State or Province',
    'zip': 'Postal Code'
}

# Zillow URL base
ZILLOW_URL_BASE = "https://www.zillow.com/homes/"

# ============================================================================
# PART 2: MLS MATRIX WEB SCRAPER CLASS
# ============================================================================

class CustomMLSExporter:
    def __init__(self):
        """Initialize the custom exporter"""
        print("🚀 Starting browser...")
        self.driver = gs.Chrome()
        self.wait = WebDriverWait(self.driver, 30)
        self.downloaded_file = None
        
    def login(self, username, password):
        """Step 1: Login to MLS Matrix - WITH IFRAME HANDLING"""
        print("\n" + "="*70)
        print("STEP 1: LOGIN")
        print("="*70)
        
        self.driver.get("https://now.mlsmatrix.com")
        time.sleep(5)
        
        try:
            # Take initial screenshot
            try:
                self.driver.save_screenshot("01_login_page.png")
                print("📸 Screenshot saved: 01_login_page.png")
            except:
                pass
            
            login_successful = False
            
            # STRATEGY 1: Try login on main page first
            print("\n📋 Strategy 1: Looking for login on main page...")
            
            try:
                username_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='text']")
                password_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='password']")
                
                username_field.send_keys(username)
                password_field.send_keys(password)
                print("   ✅ Entered credentials on main page")
                
                try:
                    login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
                    login_button.click()
                except:
                    try:
                        login_button = self.driver.find_element(By.CSS_SELECTOR, "input[type='submit']")
                        login_button.click()
                    except:
                        username_field.submit()
                
                print("   ✅ Submitted login on main page")
                time.sleep(5)
                login_successful = True
                
            except Exception as e:
                print(f"   ❌ Main page login failed: {str(e)[:100]}")
                login_successful = False
            
            # STRATEGY 2: Check for login form in iframes
            if not login_successful:
                print("\n📋 Strategy 2: Checking for iframes...")
                
                iframes = self.driver.find_elements(By.TAG_NAME, "iframe")
                print(f"   Found {len(iframes)} iframe(s)")
                
                if len(iframes) == 0:
                    print("   ❌ No iframes found, cannot proceed")
                    return False
                
                # Try each iframe
                for i, iframe in enumerate(iframes):
                    print(f"\n   Checking iframe {i+1}...")
                    
                    try:
                        self.driver.switch_to.frame(iframe)
                        time.sleep(2)
                        
                        username_field = None
                        password_field = None
                        
                        # Try by type
                        try:
                            username_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='text']")
                            password_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='password']")
                            print(f"   ✅ Found login fields in iframe {i+1}")
                        except:
                            pass
                        
                        if username_field and password_field:
                            username_field.clear()
                            username_field.send_keys(username)
                            password_field.clear()
                            password_field.send_keys(password)
                            
                            try:
                                login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
                                login_button.click()
                            except:
                                username_field.submit()
                            
                            self.driver.switch_to.default_content()
                            time.sleep(5)
                            login_successful = True
                            break
                        
                        self.driver.switch_to.default_content()
                        
                    except Exception as e:
                        print(f"   ❌ Error in iframe {i+1}: {str(e)[:100]}")
                        self.driver.switch_to.default_content()
                        continue
            
            if not login_successful:
                print("\n❌ Could not find login form anywhere")
                return False
            
            print("✅ Login successful!")
            return True
            
        except Exception as e:
            print(f"❌ Login failed with error: {e}")
            return False
    
    def click_matrix_icon(self):
        """Step 2: Click on the Matrix icon to enter Matrix application"""
        print("\n" + "="*70)
        print("STEP 2: CLICK MATRIX ICON AND SWITCH TO NEW TAB")
        print("="*70)
        
        try:
            time.sleep(5)
            
            original_window = self.driver.current_window_handle
            original_windows = set(self.driver.window_handles)
            
            matrix_clicked = False
            
            # Try clicking parent link
            try:
                matrix_link = self.wait.until(
                    EC.presence_of_element_located((
                        By.CSS_SELECTOR,
                        "a[href*='matrix/login.aspx']"
                    ))
                )
                self.driver.execute_script("arguments[0].scrollIntoView(true);", matrix_link)
                time.sleep(1)
                matrix_link.click()
                matrix_clicked = True
                print("✅ Clicked Matrix link")
            except:
                # Try direct navigation
                matrix_url = "https://now.mlsmatrix.com/matrix/login.aspx?passthrough=2&noredirect=1"
                self.driver.get(matrix_url)
                matrix_clicked = True
                print("✅ Navigated directly to Matrix URL")
            
            if not matrix_clicked:
                return False
            
            time.sleep(3)
            
            # Check if new window opened
            new_windows = set(self.driver.window_handles)
            
            if len(new_windows) > len(original_windows):
                new_window = (new_windows - original_windows).pop()
                self.driver.switch_to.window(new_window)
                print(f"✅ Switched to Matrix window")
                
                # Close original window
                if len(new_windows) > 1:
                    try:
                        self.driver.switch_to.window(original_window)
                        self.driver.close()
                        self.driver.switch_to.window(new_window)
                    except:
                        pass
            
            time.sleep(5)
            print("✅ Matrix application loaded")
            return True
            
        except Exception as e:
            print(f"❌ Error clicking Matrix icon: {e}")
            return False
    
    def navigate_to_saved_searches(self):
        """Step 3: Navigate to Saved Searches"""
        print("\n" + "="*70)
        print("STEP 3: NAVIGATE TO SAVED SEARCHES")
        print("="*70)
        
        try:
            time.sleep(2)
            
            my_matrix = None
            selectors = [
                "//span[@class='text-uppercase' and contains(text(), 'My Matrix')]",
                "//span[contains(text(), 'My Matrix')]",
            ]
            
            for selector in selectors:
                try:
                    my_matrix = self.driver.find_element(By.XPATH, selector)
                    break
                except:
                    continue
            
            if not my_matrix:
                return False
            
            actions = ActionChains(self.driver)
            actions.move_to_element(my_matrix).perform()
            time.sleep(3)
            
            link_selectors = [
                (By.CSS_SELECTOR, "a[href='/Matrix/SavedSearches']"),
                (By.XPATH, "//a[@href='/Matrix/SavedSearches']"),
            ]
            
            for by, selector in link_selectors:
                try:
                    saved_searches_link = self.wait.until(
                        EC.element_to_be_clickable((by, selector))
                    )
                    saved_searches_link.click()
                    print("✅ Clicked 'My Saved Searches'")
                    time.sleep(3)
                    return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            print(f"❌ Error navigating to Saved Searches: {e}")
            return False
    
    def click_cama_vs_mls_search(self):
        """Step 4: Click on the CAMAvsMLS saved search"""
        print("\n" + "="*70)
        print("STEP 4: CLICK CAMAvsMLS SEARCH")
        print("="*70)
        
        try:
            time.sleep(2)
            
            search_clicked = False
            
            try:
                search_link = self.wait.until(
                    EC.element_to_be_clickable((
                        By.ID, 
                        "m_sscv_m_lvSS_ssdi_2538498_ssv_m_aNameToggleAppearance"
                    ))
                )
                search_link.click()
                search_clicked = True
                print("✅ Clicked CAMAvsMLS")
            except:
                try:
                    search_link = self.driver.find_element(
                        By.XPATH, 
                        "//a[contains(text(), 'CAMAvsMLS')]"
                    )
                    search_link.click()
                    search_clicked = True
                    print("✅ Clicked CAMAvsMLS")
                except:
                    pass
            
            if not search_clicked:
                return False
            
            time.sleep(2)
            return True
            
        except Exception as e:
            print(f"❌ Error clicking CAMAvsMLS: {e}")
            return False
    
    def click_results_button(self):
        """Step 5: Click the Results button"""
        print("\n" + "="*70)
        print("STEP 5: CLICK RESULTS BUTTON")
        print("="*70)
        
        try:
            time.sleep(2)
            
            try:
                results_btn = self.wait.until(
                    EC.element_to_be_clickable((
                        By.ID,
                        "m_sscv_m_lvSS_ssdi_2538498_ssv_d_ssdv_m_btnFullSearch"
                    ))
                )
                results_btn.click()
                print("✅ Clicked Results button")
            except:
                try:
                    results_btn = self.driver.find_element(
                        By.XPATH,
                        "//a[text()='Results']"
                    )
                    results_btn.click()
                    print("✅ Clicked Results button")
                except:
                    return False
            
            time.sleep(5)
            print("✅ Results page loaded")
            return True
            
        except Exception as e:
            print(f"❌ Error clicking Results: {e}")
            return False
    
    def click_check_all(self):
        """Step 6: Click 'Check All' to select all properties"""
        print("\n" + "="*70)
        print("STEP 6: CHECK ALL PROPERTIES")
        print("="*70)
        
        try:
            time.sleep(3)
            
            try:
                check_all_link = self.wait.until(
                    EC.element_to_be_clickable((By.ID, "m_lnkCheckAllLink"))
                )
                check_all_link.click()
                print("✅ Clicked 'Check All'")
            except:
                try:
                    check_all_link = self.driver.find_element(
                        By.CSS_SELECTOR,
                        "a[title='Check All']"
                    )
                    check_all_link.click()
                    print("✅ Clicked 'Check All'")
                except:
                    return False
            
            time.sleep(2)
            return True
            
        except Exception as e:
            print(f"❌ Error clicking Check All: {e}")
            return False
    
    def click_export_button(self):
        """Step 7: Click the Export button"""
        print("\n" + "="*70)
        print("STEP 7: CLICK EXPORT BUTTON")
        print("="*70)
        
        try:
            time.sleep(2)
            
            try:
                export_span = self.wait.until(
                    EC.element_to_be_clickable((
                        By.CSS_SELECTOR,
                        "span.linkIcon.icon_export"
                    ))
                )
                export_span.click()
                print("✅ Clicked Export button")
            except:
                return False
            
            time.sleep(3)
            print("✅ Export dialog opened")
            return True
            
        except Exception as e:
            print(f"❌ Error clicking Export: {e}")
            return False
    
    def select_c3_format(self):
        """Step 8: Select C3 format from dropdown"""
        print("\n" + "="*70)
        print("STEP 8: SELECT C3 FORMAT")
        print("="*70)
        
        try:
            time.sleep(2)
            
            try:
                dropdown = self.wait.until(
                    EC.presence_of_element_located((By.ID, "m_ddExport"))
                )
                select = Select(dropdown)
                select.select_by_value("ud11476")
                print("✅ Selected C3 format")
            except:
                return False
            
            time.sleep(1)
            return True
            
        except Exception as e:
            print(f"❌ Error selecting format: {e}")
            return False
    
    def click_final_export_button(self):
        """Step 9: Click the final Export button to download"""
        print("\n" + "="*70)
        print("STEP 9: CLICK FINAL EXPORT BUTTON")
        print("="*70)
        
        try:
            time.sleep(2)
            
            try:
                final_export_btn = self.wait.until(
                    EC.element_to_be_clickable((By.ID, "m_btnExport"))
                )
                final_export_btn.click()
                print("✅ Clicked final Export button")
            except:
                return False
            
            print("\n⏳ Waiting for CSV download to complete...")
            time.sleep(10)
            
            print("✅ Export initiated!")
            return True
            
        except Exception as e:
            print(f"❌ Error clicking final Export: {e}")
            return False
    
    def run_scraper_workflow(self, username, password):
        """Run the scraper workflow"""
        print("\n" + "="*70)
        print("MLS MATRIX - SCRAPER WORKFLOW")
        print("="*70)
        
        if not self.login(username, password):
            return False
        
        if not self.click_matrix_icon():
            return False
        
        if not self.navigate_to_saved_searches():
            return False
        
        if not self.click_cama_vs_mls_search():
            return False
        
        if not self.click_results_button():
            return False
        
        if not self.click_check_all():
            return False
        
        if not self.click_export_button():
            return False
        
        if not self.select_c3_format():
            return False
        
        if not self.click_final_export_button():
            return False
        
        print("\n✅ SCRAPER WORKFLOW COMPLETE!")
        return True
    
    def close(self):
        """Close the browser"""
        self.driver.quit()
        print("🔒 Browser closed")


# ============================================================================
# PART 3: DATA COMPARISON FUNCTIONS
# ============================================================================

def format_zillow_url(address, city, state, zip_code):
    """Create a Zillow search URL from address components"""
    if pd.isna(address) or pd.isna(city) or pd.isna(zip_code):
        return None
    
    import re
    
    address_clean = str(address).strip()
    city_clean = str(city).strip()
    zip_clean = str(zip_code).strip().split('-')[0]
    
    address_clean = re.sub(r'\s+(Apt|Unit|#|Suite)\s*[\w-]*$', '', address_clean, flags=re.IGNORECASE)
    address_formatted = re.sub(r'[^\w\s-]', '', address_clean)
    address_formatted = re.sub(r'\s+', '-', address_formatted)
    
    city_formatted = re.sub(r'[^\w\s-]', '', city_clean)
    city_formatted = re.sub(r'\s+', '-', city_formatted)
    
    url_slug = f"{address_formatted}-{city_formatted}-OH-{zip_clean}_rb"
    
    return f"{ZILLOW_URL_BASE}{url_slug}/"

def read_cama_data(file_path):
    """Reads CAMA system data from a specified Excel file"""
    try:
        df_cama = pd.read_excel(file_path)
        print(f"Successfully loaded CAMA data from: {file_path}")
        return df_cama
    except FileNotFoundError:
        print(f"Error: CAMA data file not found at {file_path}")
        return None
    except Exception as e:
        print(f"Error reading CAMA data: {e}")
        return None

def values_equal(val1, val2):
    """Helper function to check if two values are equal"""
    try:
        num1 = pd.to_numeric(val1, errors='raise')
        num2 = pd.to_numeric(val2, errors='raise')

        if pd.isna(num1) and pd.isna(num2):
            return True
        elif pd.isna(num1) != pd.isna(num2):
            return False
        else:
            return np.isclose(num1, num2, equal_nan=False, rtol=1e-9, atol=NUMERIC_TOLERANCE)
    except (ValueError, TypeError):
        str1 = str(val1).strip().lower() if pd.notna(val1) else ''
        str2 = str(val2).strip().lower() if pd.notna(val2) else ''
        return str1 == str2

def categorical_match(mls_val, cama_val, mapping):
    """Check if a categorical MLS field matches expected CAMA value"""
    check_text = mapping.get('mls_check_contains', '')
    expected_if_true = mapping.get('cama_expected_if_true')
    expected_if_false = mapping.get('cama_expected_if_false')
    case_sensitive = mapping.get('case_sensitive', False)

    mls_str = str(mls_val).strip() if pd.notna(mls_val) else ''

    if not case_sensitive:
        mls_str = mls_str.lower()
        check_text = check_text.lower()

    text_found = check_text in mls_str
    expected_cama = expected_if_true if text_found else expected_if_false

    try:
        cama_numeric = pd.to_numeric(cama_val, errors='coerce')
        expected_numeric = pd.to_numeric(expected_cama, errors='coerce')

        if pd.isna(cama_numeric) and pd.isna(expected_numeric):
            return True
        elif pd.isna(cama_numeric) or pd.isna(expected_numeric):
            return False
        else:
            return np.isclose(cama_numeric, expected_numeric, equal_nan=False, rtol=1e-9, atol=NUMERIC_TOLERANCE)
    except:
        return str(cama_val).strip().lower() == str(expected_cama).strip().lower()

def calculate_difference(val1, val2):
    """Calculate the difference between two values"""
    try:
        num1 = pd.to_numeric(val1, errors='raise')
        num2 = pd.to_numeric(val2, errors='raise')

        if pd.isna(num1) or pd.isna(num2):
            return "N/A"

        diff = num1 - num2
        return f"{diff:,.2f}"
    except (ValueError, TypeError):
        return "Text difference"

def compare_data_enhanced(df_mls, df_cama, unique_id_col, cols_to_compare_mapping,
                         cols_to_compare_sum=None, cols_to_compare_categorical=None):
    """Compare MLS and CAMA dataframes with enhanced reporting"""
    if df_mls is None or df_cama is None:
        print("Cannot compare data: one or both dataframes are missing.")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    mls_id_col_name = unique_id_col.get('mls_col')
    cama_id_col_name = unique_id_col.get('cama_col')

    if mls_id_col_name not in df_mls.columns:
        print(f"Error: Column '{mls_id_col_name}' not found in MLS data.")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    if cama_id_col_name not in df_cama.columns:
        print(f"Error: Column '{cama_id_col_name}' not found in CAMA data.")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    # Rename MLS unique ID column
    df_mls_renamed = df_mls.copy()
    df_mls_renamed = df_mls_renamed.rename(columns={mls_id_col_name: cama_id_col_name})

    # Perform merges
    matched_df = pd.merge(df_mls_renamed, df_cama, on=cama_id_col_name, how='inner')
    merged_df = pd.merge(df_mls_renamed, df_cama, on=cama_id_col_name, how='outer', indicator=True)

    missing_in_cama = []
    missing_in_mls = []
    value_mismatches = []
    perfect_matches = []

    # Iterate through merged data
    for index, row in merged_df.iterrows():
        record_id = row.get(cama_id_col_name)
        merge_status = row.get('_merge')

        if merge_status == 'left_only':
            listing_num = row.get('Listing #', '')
            closed_date = row.get('Closed Date', '')
            missing_in_cama.append({
                'Parcel_ID': record_id,
                'Listing_Number': listing_num,
                'Closed_Date': closed_date
            })

        elif merge_status == 'right_only':
            missing_in_mls.append({'Parcel_ID': record_id})

        elif merge_status == 'both':
            listing_num = row.get('Listing #', '')
            salekey = row.get('SALEKEY', '')
            address = row.get(ADDRESS_COLUMNS.get('address', 'Address'), '')
            city = row.get(ADDRESS_COLUMNS.get('city', 'City'), '')
            state = row.get(ADDRESS_COLUMNS.get('state', 'State or Province'), '')
            zip_code = row.get(ADDRESS_COLUMNS.get('zip', 'Postal Code'), '')
            
            record_mismatches = []
            fields_compared = []

            # Standard 1-to-1 comparisons
            for mapping in cols_to_compare_mapping:
                mls_original_col = mapping['mls_col']
                cama_original_col = mapping['cama_col']

                if mls_original_col not in merged_df.columns or cama_original_col not in merged_df.columns:
                    continue

                mls_val = row.get(mls_original_col)
                cama_val = row.get(cama_original_col)

                # Skip if either value is blank
                mls_is_blank = pd.isna(mls_val) or (isinstance(mls_val, str) and mls_val.strip() == '')
                cama_is_blank = pd.isna(cama_val) or (isinstance(cama_val, str) and cama_val.strip() == '')

                if mls_is_blank or cama_is_blank:
                    continue

                fields_compared.append(mls_original_col)

                # Skip if zero values and setting enabled
                if SKIP_ZERO_VALUES:
                    try:
                        mls_numeric = pd.to_numeric(mls_val, errors='coerce')
                        cama_numeric = pd.to_numeric(cama_val, errors='coerce')
                        if (pd.notna(mls_numeric) and mls_numeric == 0) or (pd.notna(cama_numeric) and cama_numeric == 0):
                            continue
                    except:
                        pass

                if not values_equal(mls_val, cama_val):
                    record_mismatches.append({
                        'Parcel_ID': record_id,
                        'Listing_Number': listing_num,
                        'SALEKEY': salekey,
                        'Address': address,
                        'City': city,
                        'State': state,
                        'Zip': zip_code,
                        'Field_MLS': mls_original_col,
                        'Field_CAMA': cama_original_col,
                        'MLS_Value': mls_val,
                        'CAMA_Value': cama_val,
                        'Difference': calculate_difference(mls_val, cama_val),
                        'Zillow_URL': format_zillow_url(address, city, state, zip_code)
                    })

            # Sum comparisons
            if cols_to_compare_sum:
                for mapping in cols_to_compare_sum:
                    mls_col = mapping['mls_col']
                    cama_cols = mapping['cama_cols']

                    if mls_col not in merged_df.columns:
                        continue

                    missing_cols = [col for col in cama_cols if col not in merged_df.columns]
                    if missing_cols:
                        continue

                    mls_val = row.get(mls_col)
                    mls_is_blank = pd.isna(mls_val) or (isinstance(mls_val, str) and mls_val.strip() == '')
                    if mls_is_blank:
                        continue

                    cama_sum = 0
                    all_cama_blank = True
                    for col in cama_cols:
                        val = row.get(col)
                        if pd.notna(val):
                            all_cama_blank = False
                            try:
                                cama_sum += pd.to_numeric(val, errors='coerce')
                            except:
                                pass

                    if all_cama_blank:
                        continue

                    fields_compared.append(mls_col)

                    if SKIP_ZERO_VALUES:
                        try:
                            mls_numeric = pd.to_numeric(mls_val, errors='coerce')
                            if (pd.notna(mls_numeric) and mls_numeric == 0) or cama_sum == 0:
                                continue
                        except:
                            pass

                    if not values_equal(mls_val, cama_sum):
                        record_mismatches.append({
                            'Parcel_ID': record_id,
                            'Listing_Number': listing_num,
                            'SALEKEY': salekey,
                            'Address': address,
                            'City': city,
                            'State': state,
                            'Zip': zip_code,
                            'Field_MLS': mls_col,
                            'Field_CAMA': f"SUM({', '.join(cama_cols)})",
                            'MLS_Value': mls_val,
                            'CAMA_Value': cama_sum,
                            'Difference': calculate_difference(mls_val, cama_sum),
                            'Zillow_URL': format_zillow_url(address, city, state, zip_code)
                        })

            # Categorical comparisons
            if cols_to_compare_categorical:
                for mapping in cols_to_compare_categorical:
                    mls_col = mapping['mls_col']
                    cama_col = mapping['cama_col']

                    if mls_col not in merged_df.columns or cama_col not in merged_df.columns:
                        continue

                    mls_val = row.get(mls_col)
                    cama_val = row.get(cama_col)

                    mls_is_blank = pd.isna(mls_val) or (isinstance(mls_val, str) and mls_val.strip() == '')
                    cama_is_blank = pd.isna(cama_val) or (isinstance(cama_val, str) and cama_val.strip() == '')

                    if mls_is_blank or cama_is_blank:
                        continue

                    fields_compared.append(mls_col)

                    if not categorical_match(mls_val, cama_val, mapping):
                        check_text = mapping.get('mls_check_contains', '')
                        expected_cama = mapping.get('cama_expected_if_true') if check_text in str(mls_val).lower() else mapping.get('cama_expected_if_false')
                        
                        record_mismatches.append({
                            'Parcel_ID': record_id,
                            'Listing_Number': listing_num,
                            'SALEKEY': salekey,
                            'Address': address,
                            'City': city,
                            'State': state,
                            'Zip': zip_code,
                            'Field_MLS': mls_col,
                            'Field_CAMA': cama_col,
                            'MLS_Value': mls_val,
                            'CAMA_Value': cama_val,
                            'Expected_CAMA_Value': expected_cama,
                            'Zillow_URL': format_zillow_url(address, city, state, zip_code)
                        })

            # Perfect matches
            if not record_mismatches and fields_compared:
                perfect_matches.append({
                    'Parcel_ID': record_id,
                    'Listing_Number': listing_num,
                    'SALEKEY': salekey,
                    'Address': address,
                    'City': city,
                    'State': state,
                    'Zip': zip_code,
                    'Fields_Compared': len(fields_compared),
                    'Fields_List': ', '.join(fields_compared),
                    'Zillow_URL': format_zillow_url(address, city, state, zip_code)
                })

            value_mismatches.extend(record_mismatches)

    df_missing_cama = pd.DataFrame(missing_in_cama)
    df_missing_mls = pd.DataFrame(missing_in_mls)
    df_value_mismatches = pd.DataFrame(value_mismatches)
    df_perfect_matches = pd.DataFrame(perfect_matches)

    return df_missing_cama, df_missing_mls, df_value_mismatches, matched_df, df_perfect_matches

def report_discrepancies_enhanced(df_missing_cama, df_missing_mls, df_value_mismatches,
                                  df_perfect_matches, parcel_url_template, output_prefix='discrepancies'):
    """Generate separate reports for each type of discrepancy with hyperlinks"""
    try:
        import openpyxl
        from openpyxl.utils import get_column_letter
        from openpyxl import load_workbook
    except ImportError:
        print("Installing openpyxl...")
        import subprocess
        import sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--break-system-packages", "openpyxl"])
        import openpyxl
        from openpyxl.utils import get_column_letter
        from openpyxl import load_workbook
    
    reports_generated = []

    # Helper function to add hyperlinks
    def add_hyperlinks_to_file(filename, sheet_name, df_output, parcel_url_template):
        wb = load_workbook(filename)
        ws = wb[sheet_name]
        
        # Add Parcel_ID hyperlinks
        if 'Parcel_ID' in df_output.columns and parcel_url_template:
            parcel_col_idx = list(df_output.columns).index('Parcel_ID') + 1
            
            for row_idx in range(2, len(df_output) + 2):
                cell = ws.cell(row=row_idx, column=parcel_col_idx)
                parcel_value = cell.value
                if parcel_value and str(parcel_value).strip():
                    url = parcel_url_template.format(parcel_id=parcel_value)
                    cell.hyperlink = url
                    cell.style = 'Hyperlink'
        
        # Add Zillow hyperlinks to Address column
        if 'Address' in df_output.columns:
            address_col_idx = list(df_output.columns).index('Address') + 1
            has_location_data = all(col in df_output.columns for col in ['City', 'Zip'])
            
            if has_location_data:
                city_col_idx = list(df_output.columns).index('City') + 1
                zip_col_idx = list(df_output.columns).index('Zip') + 1
                
                for row_idx in range(2, len(df_output) + 2):
                    address_cell = ws.cell(row=row_idx, column=address_col_idx)
                    address_value = address_cell.value
                    
                    if address_value and str(address_value).strip():
                        city = ws.cell(row=row_idx, column=city_col_idx).value
                        zip_code = ws.cell(row=row_idx, column=zip_col_idx).value
                        
                        url = format_zillow_url(address_value, city, 'OH', zip_code)
                        if url:
                            address_cell.hyperlink = url
                            address_cell.style = 'Hyperlink'
        
        wb.save(filename)

    # Generate reports
    if not df_missing_cama.empty:
        filename = f"{output_prefix}_missing_in_CAMA.xlsx"
        df_output = df_missing_cama.copy()
        df_output.to_excel(filename, index=False, sheet_name='Missing in CAMA', engine='openpyxl')
        add_hyperlinks_to_file(filename, 'Missing in CAMA', df_output, parcel_url_template)
        print(f"\n✓ Missing in CAMA report: {filename} ({len(df_missing_cama)} records)")
        reports_generated.append(filename)

    if not df_missing_mls.empty:
        filename = f"{output_prefix}_missing_in_MLS.xlsx"
        df_output = df_missing_mls.copy()
        df_output.to_excel(filename, index=False, sheet_name='Missing in MLS', engine='openpyxl')
        add_hyperlinks_to_file(filename, 'Missing in MLS', df_output, parcel_url_template)
        print(f"✓ Missing in MLS report: {filename} ({len(df_missing_mls)} records)")
        reports_generated.append(filename)

    if not df_value_mismatches.empty:
        filename = f"{output_prefix}_value_mismatches.xlsx"
        df_output = df_value_mismatches.copy()
        df_output.to_excel(filename, index=False, sheet_name='Value Mismatches', engine='openpyxl')
        add_hyperlinks_to_file(filename, 'Value Mismatches', df_output, parcel_url_template)
        print(f"✓ Value Mismatches report: {filename} ({len(df_value_mismatches)} mismatches)")
        reports_generated.append(filename)

    if not df_perfect_matches.empty:
        filename = f"{output_prefix}_perfect_matches.xlsx"
        df_output = df_perfect_matches.copy()
        df_output.to_excel(filename, index=False, sheet_name='Perfect Matches', engine='openpyxl')
        add_hyperlinks_to_file(filename, 'Perfect Matches', df_output, parcel_url_template)
        print(f"✓ Perfect Matches report: {filename} ({len(df_perfect_matches)} records)")
        reports_generated.append(filename)

    return reports_generated

def find_latest_export_file(download_dir='/content'):
    """Find the most recently downloaded MLS export CSV file"""
    # Look for files matching typical MLS export patterns
    patterns = [
        'Export_*.csv',
        'export_*.csv',
        '*Export*.csv',
        'MLS*.csv'
    ]
    
    files_found = []
    for pattern in patterns:
        files_found.extend(glob.glob(os.path.join(download_dir, pattern)))
    
    if not files_found:
        return None
    
    # Return the most recently modified file
    latest_file = max(files_found, key=os.path.getmtime)
    return latest_file

# ============================================================================
# PART 4: MAIN COMBINED WORKFLOW
# ============================================================================

def main():
    print("\n" + "="*80)
    print("COMBINED MLS SCRAPER + CAMA COMPARISON WORKFLOW")
    print("="*80)
    print("\nThis workflow will:")
    print("1. Scrape fresh MLS data from MLS Matrix")
    print("2. Load existing CAMA data")
    print("3. Compare the datasets")
    print("4. Generate comprehensive reports")
    print("="*80)
    
    # ========================================================================
    # STEP 1: Get WindowId for hyperlinks
    # ========================================================================
    print("\n" + "="*80)
    print("CONFIGURATION: HYPERLINK SETUP")
    print("="*80)
    print("\n📌 How to get WindowId:")
    print("   1. Go to https://iasworld.starkcountyohio.gov/iasworld/")
    print("   2. Log in and search for any property")
    print("   3. Look at the URL and copy the windowId value")
    print("   Example: ...windowId=638981240146803746&...")
    
    DEFAULT_WINDOW_ID = "638981240146803746"
    user_input = input(f"\nEnter WindowId (or press Enter for default: {DEFAULT_WINDOW_ID}): ").strip()
    
    WINDOW_ID = user_input if user_input else DEFAULT_WINDOW_ID
    print(f"✅ Using windowId: {WINDOW_ID}\n")
    
    PARCEL_ID_URL_TEMPLATE = f"https://iasworld.starkcountyohio.gov/iasworld/Maintain/Transact.aspx?txtMaskedPin={{parcel_id}}&selYear=&userYear=&selJur=&chkShowHistory=False&chkShowChanges=&chkShowDeactivated=&PinValue={{parcel_id}}&pin=&trans_key=&windowId={WINDOW_ID}&submitFlag=true&TransPopUp=&ACflag=False&ACflag2=False"
    
    # ========================================================================
    # STEP 2: Get MLS credentials
    # ========================================================================
    print("\n" + "="*80)
    print("STEP 1: MLS MATRIX LOGIN CREDENTIALS")
    print("="*80)
    
    username = input("MLS Username: ")
    password = input("MLS Password: ")
    
    # ========================================================================
    # STEP 3: Run web scraper
    # ========================================================================
    print("\n" + "="*80)
    print("STEP 2: SCRAPING MLS DATA")
    print("="*80)
    
    exporter = CustomMLSExporter()
    
    try:
        scraper_success = exporter.run_scraper_workflow(username, password)
        
        if not scraper_success:
            print("\n❌ Scraper workflow failed. Cannot proceed with comparison.")
            exporter.close()
            return
        
        # Wait for file to be fully downloaded
        print("\n⏳ Waiting for file to finish downloading...")
        time.sleep(5)
        
        # Find the downloaded file
        mls_file = find_latest_export_file()
        
        if not mls_file:
            print("\n❌ Could not find downloaded MLS file.")
            print("   Please check your download directory.")
            exporter.close()
            return
        
        print(f"\n✅ Found MLS export file: {mls_file}")
        
        # Close browser
        exporter.close()
        
        # ====================================================================
        # STEP 4: Load and prepare data
        # ====================================================================
        print("\n" + "="*80)
        print("STEP 3: LOADING DATA")
        print("="*80)
        
        # Load MLS data
        try:
            # Try reading as CSV first
            mls_data = pd.read_csv(mls_file)
            print(f"✅ Loaded MLS data: {len(mls_data)} records")
        except:
            try:
                # If CSV fails, try Excel
                mls_data = pd.read_excel(mls_file)
                print(f"✅ Loaded MLS data: {len(mls_data)} records")
            except Exception as e:
                print(f"❌ Error loading MLS data: {e}")
                return
        
        # Load CAMA data
        cama_data = read_cama_data(CAMA_DATA_PATH)
        
        if cama_data is None:
            print("❌ Failed to load CAMA data. Cannot proceed.")
            return
        
        print(f"✅ Loaded CAMA data: {len(cama_data)} records")
        
        # ====================================================================
        # STEP 5: Run comparison
        # ====================================================================
        print("\n" + "="*80)
        print("STEP 4: COMPARING DATA")
        print("="*80)
        
        df_missing_cama, df_missing_mls, df_value_mismatches, matched_records, df_perfect_matches = \
            compare_data_enhanced(
                mls_data, 
                cama_data, 
                UNIQUE_ID_COLUMN,
                COLUMNS_TO_COMPARE, 
                cols_to_compare_sum=COLUMNS_TO_COMPARE_SUM,
                cols_to_compare_categorical=COLUMNS_TO_COMPARE_CATEGORICAL
            )
        
        # ====================================================================
        # STEP 6: Display results
        # ====================================================================
        print("\n" + "="*80)
        print("STEP 5: RESULTS SUMMARY")
        print("="*80)
        
        print(f"\n✓ Records matched: {len(matched_records)}")
        print(f"✗ Missing in CAMA: {len(df_missing_cama)}")
        print(f"✗ Missing in MLS: {len(df_missing_mls)}")
        print(f"⚠ Value mismatches: {len(df_value_mismatches)}")
        print(f"✅ Perfect matches: {len(df_perfect_matches)}")
        
        if not df_value_mismatches.empty:
            print("\n📊 Mismatches by Field:")
            mismatch_counts = df_value_mismatches['Field_MLS'].value_counts()
            for field, count in mismatch_counts.items():
                print(f"   {field}: {count} mismatches")
        
        # ====================================================================
        # STEP 7: Generate reports
        # ====================================================================
        print("\n" + "="*80)
        print("STEP 6: GENERATING REPORTS")
        print("="*80)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_prefix = f"MLS_CAMA_Report_{timestamp}"
        
        reports = report_discrepancies_enhanced(
            df_missing_cama, 
            df_missing_mls,
            df_value_mismatches, 
            df_perfect_matches,
            PARCEL_ID_URL_TEMPLATE,
            output_prefix=output_prefix
        )
        
        # ====================================================================
        # STEP 8: Download reports (if in Colab)
        # ====================================================================
        print("\n" + "="*80)
        print("WORKFLOW COMPLETE!")
        print("="*80)
        
        try:
            from google.colab import files
            print("\n📥 Downloading reports...")
            for report in reports:
                try:
                    files.download(report)
                    print(f"   ✓ Downloaded: {report}")
                except:
                    print(f"   ⚠ Could not download: {report}")
            print("✅ All reports downloaded!")
        except:
            print("\n💡 Reports saved locally:")
            for report in reports:
                print(f"   • {report}")
        
        print("\n" + "="*80)
        print("🎉 SUCCESS! Your MLS vs CAMA comparison is complete!")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Error in workflow: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        try:
            exporter.close()
        except:
            pass


# ============================================================================
# RUN THE COMBINED WORKFLOW
# ============================================================================

if __name__ == "__main__":
    main()

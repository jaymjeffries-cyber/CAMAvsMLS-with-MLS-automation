"""
Streamlit App: MLS vs CAMA Property Data Comparison
====================================================
Interactive web interface for comparing MLS and CAMA property data.

This version is optimized for Streamlit Cloud deployment and uses
file uploads instead of web scraping.
"""

import streamlit as st
import pandas as pd
import numpy as np
import io
from datetime import datetime
import re

# Page configuration
st.set_page_config(
    page_title="MLS vs CAMA Comparison Tool",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_zillow_url(address, city, state, zip_code):
    """Create a Zillow search URL from address components"""
    if pd.isna(address) or pd.isna(city) or pd.isna(zip_code):
        return None
    
    address_clean = str(address).strip()
    city_clean = str(city).strip()
    zip_clean = str(zip_code).strip().split('-')[0]
    
    address_clean = re.sub(r'\s+(Apt|Unit|#|Suite)\s*[\w-]*$', '', address_clean, flags=re.IGNORECASE)
    address_formatted = re.sub(r'[^\w\s-]', '', address_clean)
    address_formatted = re.sub(r'\s+', '-', address_formatted)
    
    city_formatted = re.sub(r'[^\w\s-]', '', city_clean)
    city_formatted = re.sub(r'\s+', '-', city_formatted)
    
    url_slug = f"{address_formatted}-{city_formatted}-OH-{zip_clean}_rb"
    
    return f"https://www.zillow.com/homes/{url_slug}/"

def values_equal(val1, val2, tolerance):
    """Helper function to check if two values are equal"""
    try:
        num1 = pd.to_numeric(val1, errors='raise')
        num2 = pd.to_numeric(val2, errors='raise')

        if pd.isna(num1) and pd.isna(num2):
            return True
        elif pd.isna(num1) != pd.isna(num2):
            return False
        else:
            return np.isclose(num1, num2, equal_nan=False, rtol=1e-9, atol=tolerance)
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
            tolerance = st.session_state.get('numeric_tolerance', 0.01)
            return np.isclose(cama_numeric, expected_numeric, equal_nan=False, rtol=1e-9, atol=tolerance)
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

def compare_data(df_mls, df_cama, config):
    """Main comparison function"""
    
    mls_id_col = config['unique_id_mls']
    cama_id_col = config['unique_id_cama']
    tolerance = config['numeric_tolerance']
    skip_zeros = config['skip_zero_values']
    
    # Rename MLS ID column to match CAMA
    df_mls_renamed = df_mls.copy()
    df_mls_renamed = df_mls_renamed.rename(columns={mls_id_col: cama_id_col})
    
    # Perform merges
    merged_df = pd.merge(df_mls_renamed, df_cama, on=cama_id_col, how='outer', indicator=True)
    
    missing_in_cama = []
    missing_in_mls = []
    value_mismatches = []
    perfect_matches = []
    
    # Process each record
    for _, row in merged_df.iterrows():
        record_id = row[cama_id_col]
        merge_status = row['_merge']
        
        if merge_status == 'left_only':
            missing_in_cama.append({
                'Parcel_ID': record_id,
                'Listing_Number': row.get('Listing #', ''),
                'Closed_Date': row.get('Closed Date', '')
            })
        
        elif merge_status == 'right_only':
            missing_in_mls.append({'Parcel_ID': record_id})
        
        elif merge_status == 'both':
            listing_num = row.get('Listing #', '')
            salekey = row.get('SALEKEY', '')
            address = row.get('Address', '')
            city = row.get('City', '')
            zip_code = row.get('Postal Code', '')
            
            record_mismatches = []
            fields_compared = []
            
            # Standard comparisons
            for mapping in config['columns_to_compare']:
                mls_col = mapping['mls_col']
                cama_col = mapping['cama_col']
                
                if mls_col not in merged_df.columns or cama_col not in merged_df.columns:
                    continue
                
                mls_val = row[mls_col]
                cama_val = row[cama_col]
                
                # Skip blanks
                if pd.isna(mls_val) or pd.isna(cama_val):
                    continue
                
                if isinstance(mls_val, str) and mls_val.strip() == '':
                    continue
                if isinstance(cama_val, str) and cama_val.strip() == '':
                    continue
                
                fields_compared.append(mls_col)
                
                # Skip zeros if configured
                if skip_zeros:
                    try:
                        mls_num = pd.to_numeric(mls_val, errors='coerce')
                        cama_num = pd.to_numeric(cama_val, errors='coerce')
                        if (pd.notna(mls_num) and mls_num == 0) or (pd.notna(cama_num) and cama_num == 0):
                            continue
                    except:
                        pass
                
                if not values_equal(mls_val, cama_val, tolerance):
                    record_mismatches.append({
                        'Parcel_ID': record_id,
                        'Listing_Number': listing_num,
                        'SALEKEY': salekey,
                        'Address': address,
                        'City': city,
                        'Zip': zip_code,
                        'Field_MLS': mls_col,
                        'Field_CAMA': cama_col,
                        'MLS_Value': mls_val,
                        'CAMA_Value': cama_val,
                        'Difference': calculate_difference(mls_val, cama_val),
                        'Zillow_URL': format_zillow_url(address, city, 'OH', zip_code)
                    })
            
            # Sum comparisons
            if 'columns_to_compare_sum' in config:
                for mapping in config['columns_to_compare_sum']:
                    mls_col = mapping['mls_col']
                    cama_cols = mapping['cama_cols']
                    
                    if mls_col not in merged_df.columns:
                        continue
                    
                    missing_cols = [col for col in cama_cols if col not in merged_df.columns]
                    if missing_cols:
                        continue
                    
                    mls_val = row[mls_col]
                    if pd.isna(mls_val):
                        continue
                    
                    cama_sum = sum(pd.to_numeric(row[col], errors='coerce') or 0 for col in cama_cols)
                    
                    fields_compared.append(mls_col)
                    
                    if skip_zeros and (pd.to_numeric(mls_val, errors='coerce') == 0 or cama_sum == 0):
                        continue
                    
                    if not values_equal(mls_val, cama_sum, tolerance):
                        record_mismatches.append({
                            'Parcel_ID': record_id,
                            'Listing_Number': listing_num,
                            'SALEKEY': salekey,
                            'Address': address,
                            'City': city,
                            'Zip': zip_code,
                            'Field_MLS': mls_col,
                            'Field_CAMA': f"SUM({', '.join(cama_cols)})",
                            'MLS_Value': mls_val,
                            'CAMA_Value': cama_sum,
                            'Difference': calculate_difference(mls_val, cama_sum),
                            'Zillow_URL': format_zillow_url(address, city, 'OH', zip_code)
                        })
            
            # Categorical comparisons
            if 'columns_to_compare_categorical' in config:
                for mapping in config['columns_to_compare_categorical']:
                    mls_col = mapping['mls_col']
                    cama_col = mapping['cama_col']
                    
                    if mls_col not in merged_df.columns or cama_col not in merged_df.columns:
                        continue
                    
                    mls_val = row[mls_col]
                    cama_val = row[cama_col]
                    
                    if pd.isna(mls_val) or pd.isna(cama_val):
                        continue
                    
                    fields_compared.append(mls_col)
                    
                    if not categorical_match(mls_val, cama_val, mapping):
                        record_mismatches.append({
                            'Parcel_ID': record_id,
                            'Listing_Number': listing_num,
                            'SALEKEY': salekey,
                            'Address': address,
                            'City': city,
                            'Zip': zip_code,
                            'Field_MLS': mls_col,
                            'Field_CAMA': cama_col,
                            'MLS_Value': mls_val,
                            'CAMA_Value': cama_val,
                            'Zillow_URL': format_zillow_url(address, city, 'OH', zip_code)
                        })
            
            if not record_mismatches and fields_compared:
                perfect_matches.append({
                    'Parcel_ID': record_id,
                    'Listing_Number': listing_num,
                    'SALEKEY': salekey,
                    'Address': address,
                    'City': city,
                    'Zip': zip_code,
                    'Fields_Compared': len(fields_compared),
                    'Fields_List': ', '.join(fields_compared),
                    'Zillow_URL': format_zillow_url(address, city, 'OH', zip_code)
                })
            
            value_mismatches.extend(record_mismatches)
    
    return {
        'missing_in_cama': pd.DataFrame(missing_in_cama),
        'missing_in_mls': pd.DataFrame(missing_in_mls),
        'value_mismatches': pd.DataFrame(value_mismatches),
        'perfect_matches': pd.DataFrame(perfect_matches)
    }

def to_excel(df):
    """Convert DataFrame to Excel bytes for download"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return output.getvalue()

# ============================================================================
# STREAMLIT APP INTERFACE
# ============================================================================

def main():
    st.title("🏠 MLS vs CAMA Property Data Comparison")
    st.markdown("### Compare Multiple Listing Service data with CAMA system data")
    
    # Sidebar configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Comparison settings
        st.subheader("Comparison Settings")
        numeric_tolerance = st.number_input(
            "Numeric Tolerance",
            min_value=0.0,
            max_value=10.0,
            value=0.01,
            step=0.01,
            help="Absolute tolerance for numeric comparisons"
        )
        
        skip_zero_values = st.checkbox(
            "Skip Zero Values",
            value=True,
            help="Skip comparisons where either value is 0"
        )
        
        # Hyperlink configuration
        st.subheader("Hyperlink Settings")
        window_id = st.text_input(
            "iasWorld Window ID",
            value="638981240146803746",
            help="Get this from your iasWorld URL"
        )
        
        st.markdown("---")
        st.markdown("### 📝 How to Use")
        st.markdown("""
        1. Upload MLS data file
        2. Upload CAMA data file
        3. Configure field mappings
        4. Run comparison
        5. Download reports
        """)
    
    # Main content area
    tab1, tab2, tab3 = st.tabs(["📤 Upload Data", "🔧 Configure Mappings", "📊 Results"])
    
    with tab1:
        st.header("Upload Data Files")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("MLS Data")
            mls_file = st.file_uploader(
                "Upload MLS file (CSV or Excel)",
                type=['csv', 'xlsx', 'xls'],
                key='mls_file'
            )
            
            if mls_file:
                try:
                    if mls_file.name.endswith('.csv'):
                        df_mls = pd.read_csv(mls_file)
                    else:
                        df_mls = pd.read_excel(mls_file)
                    
                    st.success(f"✅ Loaded {len(df_mls)} MLS records")
                    st.session_state['df_mls'] = df_mls
                    
                    with st.expander("Preview MLS Data"):
                        st.dataframe(df_mls.head(), use_container_width=True)
                    
                except Exception as e:
                    st.error(f"Error loading MLS file: {e}")
        
        with col2:
            st.subheader("CAMA Data")
            cama_file = st.file_uploader(
                "Upload CAMA file (CSV or Excel)",
                type=['csv', 'xlsx', 'xls'],
                key='cama_file'
            )
            
            if cama_file:
                try:
                    if cama_file.name.endswith('.csv'):
                        df_cama = pd.read_csv(cama_file)
                    else:
                        df_cama = pd.read_excel(cama_file)
                    
                    st.success(f"✅ Loaded {len(df_cama)} CAMA records")
                    st.session_state['df_cama'] = df_cama
                    
                    with st.expander("Preview CAMA Data"):
                        st.dataframe(df_cama.head(), use_container_width=True)
                    
                except Exception as e:
                    st.error(f"Error loading CAMA file: {e}")
    
    with tab2:
        st.header("Configure Field Mappings")
        
        if 'df_mls' in st.session_state and 'df_cama' in st.session_state:
            df_mls = st.session_state['df_mls']
            df_cama = st.session_state['df_cama']
            
            st.subheader("Unique ID Columns")
            col1, col2 = st.columns(2)
            
            with col1:
                mls_id_col = st.selectbox(
                    "MLS ID Column",
                    options=df_mls.columns.tolist(),
                    index=df_mls.columns.tolist().index('Parcel Number') if 'Parcel Number' in df_mls.columns else 0
                )
            
            with col2:
                cama_id_col = st.selectbox(
                    "CAMA ID Column",
                    options=df_cama.columns.tolist(),
                    index=df_cama.columns.tolist().index('PARID') if 'PARID' in df_cama.columns else 0
                )
            
            st.subheader("Field Mappings for Comparison")
            
            # Use default mappings
            default_mappings = [
                {'mls_col': 'Above Grade Finished Area', 'cama_col': 'SFLA'},
                {'mls_col': 'Bedrooms Total', 'cama_col': 'RMBED'},
                {'mls_col': 'Bathrooms Full', 'cama_col': 'FIXBATH'},
                {'mls_col': 'Bathrooms Half', 'cama_col': 'FIXHALF'},
            ]
            
            st.markdown("**Default Mappings:**")
            for i, mapping in enumerate(default_mappings):
                st.text(f"{i+1}. {mapping['mls_col']} ↔ {mapping['cama_col']}")
            
            st.info("💡 Using default field mappings. Advanced customization coming soon!")
            
            # Store configuration
            st.session_state['config'] = {
                'unique_id_mls': mls_id_col,
                'unique_id_cama': cama_id_col,
                'columns_to_compare': default_mappings,
                'columns_to_compare_sum': [
                    {'mls_col': 'Below Grade Finished Area', 'cama_cols': ['RECROMAREA', 'FINBSMTAREA', 'UFEATAREA']}
                ],
                'columns_to_compare_categorical': [
                    {
                        'mls_col': 'Cooling',
                        'cama_col': 'HEAT',
                        'mls_check_contains': 'Central Air',
                        'cama_expected_if_true': 1,
                        'cama_expected_if_false': 0,
                        'case_sensitive': False
                    }
                ],
                'numeric_tolerance': numeric_tolerance,
                'skip_zero_values': skip_zero_values,
                'window_id': window_id
            }
            
            st.success("✅ Configuration saved!")
        
        else:
            st.warning("⚠️ Please upload both MLS and CAMA data files first.")
    
    with tab3:
        st.header("Comparison Results")
        
        if 'df_mls' in st.session_state and 'df_cama' in st.session_state and 'config' in st.session_state:
            
            if st.button("🚀 Run Comparison", type="primary", use_container_width=True):
                with st.spinner("Running comparison... This may take a moment."):
                    try:
                        results = compare_data(
                            st.session_state['df_mls'],
                            st.session_state['df_cama'],
                            st.session_state['config']
                        )
                        
                        st.session_state['results'] = results
                        st.success("✅ Comparison complete!")
                    
                    except Exception as e:
                        st.error(f"Error during comparison: {e}")
                        st.exception(e)
            
            if 'results' in st.session_state:
                results = st.session_state['results']
                
                # Summary metrics
                st.subheader("📊 Summary")
                
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric(
                        "Missing in CAMA",
                        len(results['missing_in_cama']),
                        delta=None
                    )
                
                with col2:
                    st.metric(
                        "Missing in MLS",
                        len(results['missing_in_mls']),
                        delta=None
                    )
                
                with col3:
                    st.metric(
                        "Value Mismatches",
                        len(results['value_mismatches']),
                        delta=None
                    )
                
                with col4:
                    st.metric(
                        "Perfect Matches",
                        len(results['perfect_matches']),
                        delta=None
                    )
                
                # Display results
                st.subheader("📋 Detailed Results")
                
                result_tab1, result_tab2, result_tab3, result_tab4 = st.tabs([
                    f"Missing in CAMA ({len(results['missing_in_cama'])})",
                    f"Missing in MLS ({len(results['missing_in_mls'])})",
                    f"Value Mismatches ({len(results['value_mismatches'])})",
                    f"Perfect Matches ({len(results['perfect_matches'])})"
                ])
                
                with result_tab1:
                    if not results['missing_in_cama'].empty:
                        st.dataframe(results['missing_in_cama'], use_container_width=True)
                        st.download_button(
                            "⬇️ Download Missing in CAMA",
                            data=to_excel(results['missing_in_cama']),
                            file_name=f"missing_in_CAMA_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    else:
                        st.info("No records missing in CAMA")
                
                with result_tab2:
                    if not results['missing_in_mls'].empty:
                        st.dataframe(results['missing_in_mls'], use_container_width=True)
                        st.download_button(
                            "⬇️ Download Missing in MLS",
                            data=to_excel(results['missing_in_mls']),
                            file_name=f"missing_in_MLS_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    else:
                        st.info("No records missing in MLS")
                
                with result_tab3:
                    if not results['value_mismatches'].empty:
                        st.dataframe(results['value_mismatches'], use_container_width=True)
                        
                        # Mismatches by field
                        st.subheader("Mismatches by Field")
                        mismatch_counts = results['value_mismatches']['Field_MLS'].value_counts()
                        st.bar_chart(mismatch_counts)
                        
                        st.download_button(
                            "⬇️ Download Value Mismatches",
                            data=to_excel(results['value_mismatches']),
                            file_name=f"value_mismatches_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    else:
                        st.success("🎉 No value mismatches found!")
                
                with result_tab4:
                    if not results['perfect_matches'].empty:
                        st.dataframe(results['perfect_matches'], use_container_width=True)
                        st.download_button(
                            "⬇️ Download Perfect Matches",
                            data=to_excel(results['perfect_matches']),
                            file_name=f"perfect_matches_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    else:
                        st.info("No perfect matches found")
        
        else:
            st.warning("⚠️ Please upload data files and configure mappings first.")

if __name__ == "__main__":
    main()

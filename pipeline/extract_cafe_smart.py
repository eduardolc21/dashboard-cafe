import pandas as pd

df = pd.read_excel('agricola_diciembre_2025.xlsx', sheet_name='c-18', header=None)

# Iterate through first 10 rows to find 'Café pergamino'
found_row_idx = -1
found_col_idx = -1

for r_idx in range(10):
    row_vals = df.iloc[r_idx].values
    for c_idx, val in enumerate(row_vals):
        if isinstance(val, str) and 'café pergamino' in val.lower():
            print(f'Found at row {r_idx}, col {c_idx}: {val}')
            found_row_idx = r_idx
            found_col_idx = c_idx
            break
    if found_row_idx != -1:
        break

if found_row_idx != -1:
    # Now find Region in the same row, scanning left
    region_col = -1
    row_vals = df.iloc[found_row_idx].values
    for i in range(found_col_idx, -1, -1):
        val = row_vals[i]
        if isinstance(val, str) and 'región' in val.lower():
            region_col = i
            break
            
    print(f'Region column index: {region_col}')
    
    if region_col != -1:
        # Extract data starting from the row after the header
        # We assume data follows immediately? Or maybe a gap?
        # Let's verify row found_row_idx + 1
        print('Next row:', df.iloc[found_row_idx+1].values)
        
        # Extract
        # Region usually has merged cells, so we might need fillna(method='ffill') on the Region column?
        # Let's extract columns
        sub_df = df.iloc[found_row_idx+1:, [region_col, region_col+1, found_col_idx]].copy()
        sub_df.columns = ['Region', 'Year', 'Cafe_Pergamino']
        
        # Forward fill Region?
        # In the sample: 
        # Row 3: Total Nacional
        # Row 4: NaN (Total Nacional 2025?)
        # Row 5: Amazonas 2024
        # Row 6: NaN (Amazonas 2025?)
        # So Region needs ffill.
        
        sub_df['Region'] = sub_df['Region'].ffill()
        
        # Clean: remove rows where Region is effectively empty or total lines?
        # Keep all relevant data for now.
        
        print(sub_df.head(10).to_string())
        sub_df.to_csv('pipeline/extracted_cafe_data.csv', index=False)
        print('Saved to pipeline/extracted_cafe_data.csv')

else:
    print('Could not find header row with Café pergamino')


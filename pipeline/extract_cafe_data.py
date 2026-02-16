import pandas as pd

df = pd.read_excel('agricola_diciembre_2025.xlsx', sheet_name='c-18', header=None)
row2 = df.iloc[2].values
# Find index of 'Café pergamino'
try:
    # Use strict or loose matching
    target_col = -1
    for i, val in enumerate(row2):
        if isinstance(val, str) and 'café pergamino' in val.lower():
            target_col = i
            break
            
    if target_col != -1:
        print(f'Found target at column {target_col}: {row2[target_col]}')
        
        # Find the Region column to the left
        region_col = -1
        for i in range(target_col, -1, -1):
            if isinstance(row2[i], str) and 'región' in row2[i].lower():
                region_col = i
                break
        
        print(f'Found Region at column {region_col}')
        
        if region_col != -1:
            # Extract data
            data = df.iloc[3:, [region_col, region_col+1, target_col]].copy()
            data.columns = ['Region', 'Year', 'Cafe_Pergamino']
            # Clean data: drop rows where Region or Year is NaN? 
            # Note: Region might be NaN if it's merged cells. But usually pandas fills merged cells with NaN except the first one?
            # Or the structure is detailed.
            print(data.head(20).to_string())
            
            # Save this to a CSV for easier processing later?
            data.to_csv('pipeline/extracted_cafe_data.csv', index=False)
            print('Saved extracted data to pipeline/extracted_cafe_data.csv')
            
    else:
        print('Café pergamino not found in row 2')
        print(row2)

except Exception as e:
    print(e)


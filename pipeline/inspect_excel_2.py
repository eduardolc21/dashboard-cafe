import pandas as pd

try:
    df = pd.read_excel('agricola_diciembre_2025.xlsx', sheet_name='c-18')
    print('Shape:', df.shape)
    print('\n--- First 20 Rows ---')
    print(df.head(20).to_string())
    
    # Search again for 'cafe' (case-insensitive) anywhere
    print('\n--- Searching for cafe ---')
    mask = df.astype(str).apply(lambda col: col.str.contains('cafe|café', case=False, na=False)).any(axis=1)
    found_rows = df[mask]
    if not found_rows.empty:
        print(found_rows.head(5).to_string())
    else:
        print('Cafe/Café not found.')
        
except Exception as e:
    print(f'Error: {e}')


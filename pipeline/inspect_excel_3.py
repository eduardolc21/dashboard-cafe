import pandas as pd

df = pd.read_excel('agricola_diciembre_2025.xlsx', sheet_name='c-18', header=2)
# The header is now the row with 'Región', 'Años', 'Trigo' etc.
# Find the column index for 'Café pergamino'
cols = list(df.columns)
print('Columns:', cols)

try:
    idx = cols.index('Café pergamino')
    print(f'Found Café pergamino at index {idx}')
    
    # We also need the Region and Year. 
    # Since the sheet has repeated 'Región' columns, we need the one corresponding to this block?
    # Or maybe the first Region column applies to the whole row?
    # Let's see if the Region columns are identical.
    
    # Let's print a few rows with Region and Café pergamino
    # We'll take column 0 (Región), column 1 (Años), and column idx (Café pergamino)
    # However, looking at the previous output, 'Región' appears multiple times.
    # Usually in these reports, the data is just wide and the Region is repeated for readability or it's separate tables pasted side-by-side.
    
    # Let's check if the Region columns are consistent.
    print(df.iloc[:5, [0, idx]].to_string())

except ValueError:
    print('Café pergamino not found in columns')


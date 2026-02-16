import pandas as pd

try:
    xl = pd.ExcelFile('agricola_diciembre_2025.xlsx')
    print('Sheets:', xl.sheet_names)
    
    # Try reading the sheet if user mentioned it
    sheet_name = 'c-18' # user said 'c-18' name
    if sheet_name in xl.sheet_names:
        df = pd.read_excel('agricola_diciembre_2025.xlsx', sheet_name=sheet_name)
        print(f'\n--- Preview of Sheet {sheet_name} ---')
        print(df.head(10))
        
        # User said 'Cafe pergamino es el nombre, que debes ubicar'
        # Might be searching for a string 'Cafe pergamino' anywhere
        print('\n--- Searching for Cafe pergamino ---')
        # Simple search across string columns
        mask = df.astype(str).apply(lambda x: x.str.contains('Cafe pergamino', case=False, na=False)).any(axis=1)
        found_rows = df[mask]
        if not found_rows.empty:
            print(found_rows)
        else:
            print('Cafe pergamino not found in rows.')
            
    else:
        print(f'Sheet {sheet_name} not found.')

except Exception as e:
    print(f'Error: {e}')


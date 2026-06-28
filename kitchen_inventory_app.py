import streamlit as st
import pandas as pd
import json
from pathlib import Path
from datetime import datetime
import urllib.request

# Google Drive backup settings
DRIVE_WEBHOOK = "https://script.google.com/macros/s/AKfycbxk7wLMACqfQoTPB0nFaU_clROD6Z3L8-htZHUsaZVdOSCz9u6FIsenQUnIy9-cqMaa/exec"
DRIVE_FOLDER_ID = "1ZuGbkUh8jAIpKfiEQ2DTtuFd7AFUFAxT"

def backup_to_drive(filename, content_str):
    """Send a backup to Google Drive via Apps Script webhook."""
    try:
        payload = json.dumps({
            "folder_id": DRIVE_FOLDER_ID,
            "filename": filename,
            "content": content_str
        }).encode("utf-8")
        req = urllib.request.Request(
            DRIVE_WEBHOOK,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass  # Backup is best-effort, never block the app

# Set page config
st.set_page_config(
    page_title="Kitchen Inventory Manager",
    page_icon="🍽️",
    layout="wide"
)

# PIN Authentication
def check_password():
    """Returns `True` if the user entered the correct PIN."""
    
    def password_entered():
        """Checks whether a password entered by the user is correct."""
        if st.session_state["pin_input"] == st.secrets.get("app_pin", "1964"):
            st.session_state["pin_correct"] = True
            del st.session_state["pin_input"]  # Don't store PIN
        else:
            st.session_state["pin_correct"] = False

    # Return True if PIN is already validated
    if st.session_state.get("pin_correct", False):
        return True

    # Show PIN input form
    st.title("Kitchen Inventory Access")
    st.text_input(
        "Enter PIN to access:",
        type="password",
        on_change=password_entered,
        key="pin_input"
    )
    
    if "pin_correct" in st.session_state and not st.session_state["pin_correct"]:
        st.error("Incorrect PIN. Please try again.")
    
    return False

# Check PIN before showing app
if not check_password():
    st.stop()

# Initialize session state for data persistence
if 'master_list' not in st.session_state:
    st.session_state.master_list = []
    
if 'current_inventory' not in st.session_state:
    st.session_state.current_inventory = []

if 'inventory_date' not in st.session_state:
    st.session_state.inventory_date = datetime.now().strftime("%Y-%m-%d")

# Initialize input clearing flags
if 'clear_inputs' not in st.session_state:
    st.session_state.clear_inputs = False
    
if 'search_key' not in st.session_state:
    st.session_state.search_key = 0

# File paths for data storage
MASTER_LIST_FILE = Path("master_list.json")
CURRENT_INVENTORY_FILE = Path("current_inventory.json")

# Load/Save functions
def load_master_list():
    """Load master list from GitHub or local fallback"""
    github_url = "https://raw.githubusercontent.com/Mvilliers/InventoryClaude/main/master_list.json"
    
    try:
        with urllib.request.urlopen(github_url, timeout=5) as response:
            data = json.loads(response.read())
            # Handle both plain list and wrapped formats
            if isinstance(data, list):
                st.session_state.master_list = data
            elif isinstance(data, dict):
                st.session_state.master_list = data.get('inventory', [])
            return
    except Exception as e:
        pass
    
    if MASTER_LIST_FILE.exists():
        with open(MASTER_LIST_FILE, 'r') as f:
            data = json.load(f)
            if isinstance(data, list):
                st.session_state.master_list = data
            elif isinstance(data, dict):
                st.session_state.master_list = data.get('inventory', [])
    else:
        st.session_state.master_list = []

def save_master_list():
    """Save master list to file and back up to Google Drive"""
    with open(MASTER_LIST_FILE, 'w') as f:
        json.dump(st.session_state.master_list, f, indent=2)
    # Backup to Google Drive
    backup_to_drive('master_list.json', json.dumps(st.session_state.master_list, indent=2))

def load_current_inventory():
    """Load current inventory session"""
    if CURRENT_INVENTORY_FILE.exists():
        with open(CURRENT_INVENTORY_FILE, 'r') as f:
            data = json.load(f)
            st.session_state.current_inventory = data.get('inventory', [])
            st.session_state.inventory_date = data.get('date', datetime.now().strftime("%Y-%m-%d"))

def save_current_inventory():
    """Save current inventory session and back up to Google Drive"""
    data = {
        'date': st.session_state.inventory_date,
        'inventory': st.session_state.current_inventory
    }
    with open(CURRENT_INVENTORY_FILE, 'w') as f:
        json.dump(data, f, indent=2)
    # Backup to Google Drive
    backup_to_drive('current_inventory.json', json.dumps(data, indent=2))

# Load data on startup
if not st.session_state.master_list:
    load_master_list()
if not st.session_state.current_inventory:
    load_current_inventory()

# Sidebar navigation
st.sidebar.title("Kitchen Inventory")
page = st.sidebar.radio(
    "Navigation",
    ["Take Inventory", "Review & Edit", "Complete & Export", "Master List"]
)

st.sidebar.markdown("---")
st.sidebar.info(f"**Inventory Date:** {st.session_state.inventory_date}")

# Add new inventory session button
if st.sidebar.button("Start New Inventory Session"):
    st.session_state.current_inventory = []
    st.session_state.inventory_date = datetime.now().strftime("%Y-%m-%d")
    save_current_inventory()
    st.rerun()

# ============================================================================
# PAGE 1: TAKE INVENTORY
# ============================================================================
if page == "Take Inventory":
    st.title("Take Inventory")
    st.markdown("Enter items as you see them.")
    
    # Search/autocomplete section
    st.markdown("### Search or Add Item")
    
    # Create list of item names for autocomplete
    item_names = [item['name'] for item in st.session_state.master_list]
    
    # Text input with autocomplete-like behavior using selectbox
    search_term = st.text_input(
        "Item name",
        key=f"item_search_{st.session_state.search_key}",
        placeholder="Start typing...",
        value=""
    )
    
    # Filter items based on search
    if search_term:
        filtered_items = [name for name in item_names if search_term.lower() in name.lower()]
        
        if filtered_items:
            selected_item_name = st.selectbox(
                "Select item:",
                options=filtered_items,
                key="item_select"
            )
        else:
            st.info(f"'{search_term}' not found. Add as new item below.")
            selected_item_name = None
    else:
        selected_item_name = None
    
    # Item details and quantity entry
    if search_term:
        # Find item in master list
        item_data = None
        if selected_item_name:
            item_data = next((item for item in st.session_state.master_list if item['name'] == selected_item_name), None)
        
        if item_data:
            # Existing item
            st.markdown("---")
            
            # Display in a more mobile-friendly vertical layout
            st.write(f"**{item_data['name']}**")
            st.write(f"Unit: {item_data['unit']} | Price: ${item_data['price']:.2f}/{item_data['unit']}")
            
            quantity = st.number_input(
                "Quantity",
                min_value=0.0,
                step=0.5,
                key=f"quantity_input_{st.session_state.search_key}",
                value=None,
                placeholder="Enter quantity"
            )
            
            # Check if item already exists in current inventory
            existing_entry = next((inv for inv in st.session_state.current_inventory if inv['name'] == item_data['name']), None)
            
            if existing_entry:
                st.warning(f"{item_data['name']} already has {existing_entry['quantity']} {existing_entry['unit']} entered.")
                add_mode = st.radio("Action:", ["Add to existing", "Replace existing"], horizontal=True)
            else:
                add_mode = "new"
            
            if st.button("Add to Inventory", type="primary", use_container_width=True):
                if quantity and quantity > 0:
                    extended_price = quantity * item_data['price']
                    
                    if existing_entry and add_mode == "Add to existing":
                        # Add to existing quantity
                        existing_entry['quantity'] += quantity
                        existing_entry['extended_price'] = existing_entry['quantity'] * existing_entry['price']
                        st.success(f"Added {quantity} {item_data['unit']} to existing entry. New total: {existing_entry['quantity']}")
                    elif existing_entry and add_mode == "Replace existing":
                        # Replace quantity
                        existing_entry['quantity'] = quantity
                        existing_entry['extended_price'] = quantity * item_data['price']
                        st.success(f"Replaced quantity with {quantity} {item_data['unit']}")
                    else:
                        # New entry
                        inventory_entry = {
                            'name': item_data['name'],
                            'category': item_data['category'],
                            'unit': item_data['unit'],
                            'price': item_data['price'],
                            'quantity': quantity,
                            'extended_price': extended_price
                        }
                        st.session_state.current_inventory.append(inventory_entry)
                        st.success(f"Added {quantity} {item_data['unit']} of {item_data['name']} (${extended_price:.2f})")
                    
                    save_current_inventory()
                    # Increment key to reset inputs
                    st.session_state.search_key += 1
                    st.rerun()
                else:
                    st.error("Please enter a quantity greater than 0")
        
        else:
            # New item - not in master list
            st.markdown("---")
            st.subheader("Add New Item")
            
            new_item_name = st.text_input("Item Name", value=search_term)
            
            categories = ["MEAT & PRODUCTS", "SEAFOOD", "Refridgerator", "Freezer", "DAIRY, CHEESES ETC.", "DRY STORAGE", "BAR STORAGE ROOM", "SPICES / DRY HERBS", "CHEF'S OFFICE", "GARDE MANGER STATION", "SERVICE COOLER", "misc", "prep room"]
            new_category = st.selectbox("Category", categories)
            
            units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
            new_unit = st.selectbox("Unit", units)
            
            new_quantity = st.number_input("Quantity", min_value=0.0, step=0.5, value=None, placeholder="Enter quantity", key=f"new_qty_{st.session_state.search_key}")
            
            st.info("Price will be added later before export")
            
            if st.button("Add New Item to Inventory", type="primary", use_container_width=True):
                if new_item_name and new_quantity and new_quantity > 0:
                    # Add to master list (with price as 0 for now)
                    new_master_item = {
                        'name': new_item_name,
                        'category': new_category,
                        'unit': new_unit,
                        'price': 0.0
                    }
                    st.session_state.master_list.append(new_master_item)
                    save_master_list()
                    
                    # Add to current inventory
                    inventory_entry = {
                        'name': new_item_name,
                        'category': new_category,
                        'unit': new_unit,
                        'price': 0.0,
                        'quantity': new_quantity,
                        'extended_price': 0.0
                    }
                    st.session_state.current_inventory.append(inventory_entry)
                    save_current_inventory()
                    
                    st.success(f"Added {new_item_name} to master list and inventory! Remember to add price later.")
                    # Increment key to reset inputs
                    st.session_state.search_key += 1
                    st.rerun()
                else:
                    st.error("Please enter item name and quantity")
    
    # Display current inventory entries
    st.markdown("---")
    st.subheader("Current Inventory Entries")
    
    if st.session_state.current_inventory:
        # Create dataframe for display
        df = pd.DataFrame(st.session_state.current_inventory)
        df['extended_price'] = df['extended_price'].apply(lambda x: f"${x:.2f}")
        df['price'] = df['price'].apply(lambda x: f"${x:.2f}")
        
        # Reorder columns
        df = df[['name', 'quantity', 'unit', 'price', 'extended_price', 'category']]
        df.columns = ['Item', 'Quantity', 'Unit', 'Price/Unit', 'Extended Price', 'Category']
        
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        # Show total
        total = sum([item['extended_price'] for item in st.session_state.current_inventory])
        st.metric("Current Total", f"${total:.2f}")
    else:
        st.info("No items entered yet. Start by searching for an item above.")

# ============================================================================
# PAGE 2: REVIEW & EDIT
# ============================================================================
elif page == "Review & Edit":
    st.title("Review & Edit Inventory")
    
    if not st.session_state.current_inventory:
        st.info("No inventory entries yet. Go to 'Take Inventory' to start.")
    else:
        # Group by category
        df = pd.DataFrame(st.session_state.current_inventory)
        
        # Show items missing prices
        missing_prices = df[df['price'] == 0.0]
        if len(missing_prices) > 0:
            st.warning(f"{len(missing_prices)} item(s) need pricing before export")
        
        # Display by category
        categories = df['category'].unique()
        
        for category in sorted(categories):
            with st.expander(f"{category}", expanded=True):
                cat_df = df[df['category'] == category].copy()
                
                for idx, row in cat_df.iterrows():
                    st.markdown(f"**{row['name']}**")
                    
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        new_qty = st.number_input(
                            f"Quantity ({row['unit']})",
                            value=float(row['quantity']),
                            min_value=0.0,
                            step=0.5,
                            key=f"edit_qty_{idx}"
                        )
                    with col2:
                        if st.button("Delete", key=f"delete_{idx}", use_container_width=True):
                            st.session_state.current_inventory = [
                                item for item in st.session_state.current_inventory
                                if item['name'] != row['name']
                            ]
                            save_current_inventory()
                            st.rerun()
                    
                    st.write(f"Price: ${row['price']:.2f} | Extended: ${row['extended_price']:.2f}")
                    st.markdown("---")
                    
                    # Update quantity if changed
                    if new_qty != row['quantity']:
                        for item in st.session_state.current_inventory:
                            if item['name'] == row['name']:
                                item['quantity'] = new_qty
                                item['extended_price'] = new_qty * item['price']
                                break
                        save_current_inventory()
                        st.rerun()
                
                # Category subtotal
                cat_total = cat_df['extended_price'].sum()
                st.markdown(f"**Category Subtotal: ${cat_total:.2f}**")
        
        # Grand total
        st.markdown("---")
        grand_total = df['extended_price'].sum()
        st.metric("**Grand Total**", f"${grand_total:.2f}")

# ============================================================================
# PAGE 3: COMPLETE & EXPORT
# ============================================================================
elif page == "Complete & Export":
    st.title("Complete & Export")
    
    if not st.session_state.current_inventory:
        st.info("No inventory to export. Go to 'Take Inventory' to start.")
    else:
        df = pd.DataFrame(st.session_state.current_inventory)
        
        # Check for missing prices
        missing_prices = df[df['price'] == 0.0]
        
        if len(missing_prices) > 0:
            st.subheader("Add Missing Prices")
            st.warning(f"{len(missing_prices)} item(s) need pricing")
            
            for idx, row in missing_prices.iterrows():
                st.markdown(f"**{row['name']}** ({row['quantity']} {row['unit']})")
                
                col1, col2 = st.columns([2, 1])
                with col1:
                    new_price = st.number_input(
                        f"Price per {row['unit']}",
                        min_value=0.0,
                        value=0.0,
                        step=0.01,
                        key=f"price_{idx}"
                    )
                with col2:
                    if st.button("Update", key=f"update_price_{idx}", use_container_width=True):
                        # Find by name, not index, to avoid DataFrame index mismatch
                        for item in st.session_state.current_inventory:
                            if item['name'] == row['name']:
                                item['price'] = new_price
                                item['extended_price'] = new_price * item['quantity']
                                break
                        
                        # Update master list too
                        master_item = next((item for item in st.session_state.master_list if item['name'] == row['name']), None)
                        if master_item:
                            master_item['price'] = new_price
                            save_master_list()
                        
                        save_current_inventory()
                        st.rerun()
            
            st.markdown("---")
        
        # Preview
        st.subheader("Export Preview")
        
        # Group by category and calculate totals
        categories = df.groupby('category').agg({
            'extended_price': 'sum'
        }).sort_index()
        
        for category, row in categories.iterrows():
            st.write(f"**{category}:** ${row['extended_price']:.2f}")
        
        st.markdown("---")
        grand_total = df['extended_price'].sum()
        st.metric("Grand Total", f"${grand_total:.2f}")
        
        # Export button
        if len(missing_prices) == 0:
            st.markdown("---")
            st.subheader("Export to Excel")
            
            if st.button("Export Inventory to Excel", type="primary", use_container_width=True):
                try:
                    from openpyxl import Workbook
                    from openpyxl.styles import Font, Alignment, PatternFill
                    from datetime import datetime
                    import io
                    
                    # Create workbook
                    wb = Workbook()
                    ws = wb.active
                    ws.title = "Kitchen Inv."
                    
                    # Add date header
                    ws['A1'] = datetime.now().strftime("%Y-%m-%d")
                    
                    # Track current row
                    current_row = 2
                    
                    # Get inventory grouped by category
                    inventory_df = pd.DataFrame(st.session_state.current_inventory)
                    
                    # Category order to match original
                    category_order = [
                        "DAIRY, CHEESES ETC.",
                        "Refridgerator",  
                        "MEAT & PRODUCTS",
                        "Freezer",
                        "BAR STORAGE ROOM",
                        "DRY STORAGE",
                        "SEAFOOD",
                        "SPICES / DRY HERBS",
                        "SERVICE COOLER",
                        "misc",
                        "GARDE MANGER STATION",
                        "prep room",
                        "CHEF'S OFFICE"
                    ]
                    
                    # Get all categories in inventory, maintaining order
                    categories_in_inventory = []
                    for cat in category_order:
                        if cat in inventory_df['category'].values:
                            categories_in_inventory.append(cat)
                    
                    # Add any categories not in the standard order
                    for cat in inventory_df['category'].unique():
                        if cat not in categories_in_inventory:
                            categories_in_inventory.append(cat)
                    
                    grand_total = 0
                    black_fill = PatternFill(start_color="000000", end_color="000000", fill_type="solid")
                    
                    for category in categories_in_inventory:
                        # Category header
                        ws[f'A{current_row}'] = category
                        ws[f'A{current_row}'].font = Font(bold=True)
                        
                        # Column headers with QTY
                        ws[f'B{current_row}'] = 'QTY'
                        ws[f'C{current_row}'] = 'PER'
                        ws[f'D{current_row}'] = 'PPU'
                        ws[f'E{current_row}'] = 'EXT:'
                        current_row += 1
                        
                        # Blank row
                        current_row += 1
                        
                        # Get items in this category
                        cat_items = inventory_df[inventory_df['category'] == category].sort_values('name')
                        
                        # Add items
                        category_total = 0
                        for _, item in cat_items.iterrows():
                            ws[f'A{current_row}'] = item['name']
                            ws[f'B{current_row}'] = item['quantity']
                            ws[f'C{current_row}'] = item['unit']
                            ws[f'D{current_row}'] = item['price']
                            ws[f'E{current_row}'] = item['extended_price']
                            
                            # Format numbers
                            ws[f'B{current_row}'].number_format = '0.00'
                            ws[f'D{current_row}'].number_format = '$#,##0.00'
                            ws[f'E{current_row}'].number_format = '$#,##0.00'
                            
                            category_total += item['extended_price']
                            current_row += 1
                        
                        # Category subtotal
                        ws[f'A{current_row}'] = f'{category} TOTAL:'
                        ws[f'A{current_row}'].font = Font(bold=True)
                        ws[f'E{current_row}'] = category_total
                        ws[f'E{current_row}'].font = Font(bold=True)
                        ws[f'E{current_row}'].number_format = '$#,##0.00'
                        
                        grand_total += category_total
                        current_row += 1
                        
                        # Black separator row between categories
                        for col in ['A', 'B', 'C', 'D', 'E']:
                            ws[f'{col}{current_row}'].fill = black_fill
                        current_row += 1
                    
                    # Add extra blank row before grand total
                    current_row += 1
                    
                    # Grand total with explicit value assignment
                    ws[f'A{current_row}'] = 'GRAND TOTAL:'
                    ws[f'A{current_row}'].font = Font(bold=True, size=14)
                    ws[f'E{current_row}'].value = grand_total
                    ws[f'E{current_row}'].font = Font(bold=True, size=14)
                    ws[f'E{current_row}'].number_format = '$#,##0.00'
                    
                    # Adjust column widths
                    ws.column_dimensions['A'].width = 35
                    ws.column_dimensions['B'].width = 10
                    ws.column_dimensions['C'].width = 12
                    ws.column_dimensions['D'].width = 10
                    ws.column_dimensions['E'].width = 12
                    
                    # Save to bytes
                    excel_buffer = io.BytesIO()
                    wb.save(excel_buffer)
                    excel_buffer.seek(0)
                    
                    # Provide download
                    filename = f"Kitchen_Inventory_{datetime.now().strftime('%Y%m%d')}.xlsx"
                    st.download_button(
                        label="Download Excel File",
                        data=excel_buffer,
                        file_name=filename,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                        use_container_width=True
                    )
                    st.success("Excel file ready for download!")
                    
                except Exception as e:
                    st.error(f"Error creating Excel file: {str(e)}")
                    st.exception(e)
        else:
            st.info("Complete pricing above before exporting")

# ============================================================================
# PAGE 4: MASTER LIST
# ============================================================================
elif page == "Master List":
    st.title("Master Item List")
    
    tab1, tab2, tab3 = st.tabs(["View/Edit Items", "Add New Item", "Import from Excel"])
    
    with tab1:
        if st.session_state.master_list:
            # Search/filter
            search = st.text_input("Search items", placeholder="Filter by name...")
            
            df = pd.DataFrame(st.session_state.master_list)
            
            if search:
                df = df[df['name'].str.contains(search, case=False)]
            
            # Sort by category then name
            df = df.sort_values(['category', 'name'])
            
            st.write(f"**{len(df)} items**")
            
            # Editable display
            for idx, row in df.iterrows():
                with st.expander(f"{row['name']} - {row['category']}"):
                    new_name = st.text_input("Name", value=row['name'], key=f"name_{idx}")
                    
                    categories = ["MEAT & PRODUCTS", "SEAFOOD", "Refridgerator", "Freezer", "DAIRY, CHEESES ETC.", "DRY STORAGE", "BAR STORAGE ROOM", "SPICES / DRY HERBS", "CHEF'S OFFICE", "GARDE MANGER STATION", "SERVICE COOLER", "misc", "prep room"]
                    cat_idx = categories.index(row['category']) if row['category'] in categories else 0
                    new_category = st.selectbox("Category", categories, index=cat_idx, key=f"cat_{idx}")
                    
                    units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
                    unit_idx = units.index(row['unit']) if row['unit'] in units else 0
                    new_unit = st.selectbox("Unit", units, index=unit_idx, key=f"unit_{idx}")
                    
                    new_price = st.number_input("Price", value=float(row['price']), step=0.01, key=f"mprice_{idx}")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("Save Changes", key=f"save_{idx}", use_container_width=True):
                            st.session_state.master_list[idx] = {
                                'name': new_name,
                                'category': new_category,
                                'unit': new_unit,
                                'price': new_price
                            }
                            save_master_list()
                            st.success("Saved!")
                            st.rerun()
                    with col2:
                        if st.button("Delete Item", key=f"del_{idx}", use_container_width=True):
                            st.session_state.master_list.pop(idx)
                            save_master_list()
                            st.rerun()
        else:
            st.info("No items in master list yet")
    
    with tab2:
        st.subheader("Add New Item to Master List")
        
        add_name = st.text_input("Item Name")
        
        categories = ["MEAT & PRODUCTS", "SEAFOOD", "Refridgerator", "Freezer", "DAIRY, CHEESES ETC.", "DRY STORAGE", "BAR STORAGE ROOM", "SPICES / DRY HERBS", "CHEF'S OFFICE", "GARDE MANGER STATION", "SERVICE COOLER", "misc", "prep room"]
        add_category = st.selectbox("Category", categories)
        
        units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
        add_unit = st.selectbox("Unit", units)
        
        add_price = st.number_input("Price per Unit", min_value=0.0, step=0.01)
        
        if st.button("Add to Master List", type="primary", use_container_width=True):
            if add_name:
                new_item = {
                    'name': add_name,
                    'category': add_category,
                    'unit': add_unit,
                    'price': add_price
                }
                st.session_state.master_list.append(new_item)
                save_master_list()
                st.success(f"Added {add_name} to master list!")
                st.rerun()
            else:
                st.error("Please enter an item name")
    
    with tab3:
        st.subheader("Import Items from Excel")
        st.markdown("Upload your existing inventory Excel file to bulk-load all items into the master list.")
        
        uploaded_file = st.file_uploader("Choose an Excel file", type=['xlsx', 'xls'])
        
        if uploaded_file is not None:
            try:
                # Read the Excel file
                df = pd.read_excel(uploaded_file, sheet_name='Kitchen Inv.', header=None)
                
                # Extract items
                master_list_import = []
                current_category = None
                
                for idx in range(len(df)):
                    row = df.iloc[idx]
                    
                    # Skip first row (date)
                    if idx == 0:
                        continue
                    
                    # Check if this is a category header
                    if pd.notna(row[0]) and isinstance(row[0], str) and pd.isna(row[1]):
                        if row[2] == 'PER' or pd.isna(row[2]):
                            current_category = row[0].strip()
                            continue
                    
                    # Skip blank rows
                    if pd.isna(row[0]):
                        continue
                    
                    # Process item rows
                    if pd.notna(row[0]) and isinstance(row[0], str) and current_category:
                        item_name = row[0].strip()
                        unit = row[2] if pd.notna(row[2]) else "ea"
                        price = float(row[3]) if pd.notna(row[3]) else 0.0
                        
                        # Only add if it looks like a real item
                        if unit != 'PER' and unit != 'PPU' and unit != 'EXT:':
                            master_list_import.append({
                                'name': item_name,
                                'category': current_category,
                                'unit': unit,
                                'price': price
                            })
                
                st.success(f"Found {len(master_list_import)} items in the Excel file")
                
                # Show preview
                if master_list_import:
                    st.markdown("**Preview (first 20 items):**")
                    preview_df = pd.DataFrame(master_list_import[:20])
                    st.dataframe(preview_df, use_container_width=True, hide_index=True)
                    
                    # Import options
                    st.markdown("---")
                    import_mode = st.radio(
                        "Import mode:",
                        ["Replace entire master list", "Add to existing master list"],
                        help="Replace will delete all current items. Add will keep existing items and add new ones."
                    )
                    
                    if st.button("Import Items", type="primary", use_container_width=True):
                        if import_mode == "Replace entire master list":
                            st.session_state.master_list = master_list_import
                        else:
                            # Add new items, skip duplicates
                            existing_names = {item['name'] for item in st.session_state.master_list}
                            new_items = [item for item in master_list_import if item['name'] not in existing_names]
                            st.session_state.master_list.extend(new_items)
                            st.info(f"Added {len(new_items)} new items (skipped {len(master_list_import) - len(new_items)} duplicates)")
                        
                        save_master_list()
                        st.success(f"Successfully imported {len(master_list_import)} items!")
                        st.rerun()
                        
            except Exception as e:
                st.error(f"Error reading Excel file: {str(e)}")
                st.info("Make sure the file has a 'Kitchen Inv.' sheet with the standard format.")

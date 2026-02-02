import streamlit as st
import pandas as pd
import json
from pathlib import Path
from datetime import datetime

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
    st.title("🔒 Kitchen Inventory Access")
    st.text_input(
        "Enter PIN to access:",
        type="password",
        on_change=password_entered,
        key="pin_input"
    )
    
    if "pin_correct" in st.session_state and not st.session_state["pin_correct"]:
        st.error("😕 Incorrect PIN. Please try again.")
    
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

# File paths for data storage
MASTER_LIST_FILE = Path("master_list.json")
CURRENT_INVENTORY_FILE = Path("current_inventory.json")

# Load/Save functions
def load_master_list():
    """Load master list from file"""
    if MASTER_LIST_FILE.exists():
        with open(MASTER_LIST_FILE, 'r') as f:
            st.session_state.master_list = json.load(f)
    else:
        # Initialize with some sample data
        st.session_state.master_list = [
            {"name": "Tomatoes", "category": "Produce", "unit": "cases", "price": 45.00},
            {"name": "Chicken Breast", "category": "Meat", "unit": "pounds", "price": 3.50},
            {"name": "Milk", "category": "Dairy", "unit": "gallons", "price": 4.25},
            {"name": "Rice", "category": "Dry Storage", "unit": "pounds", "price": 0.85},
            {"name": "Salmon", "category": "Seafood", "unit": "pounds", "price": 12.00},
        ]
        save_master_list()

def save_master_list():
    """Save master list to file"""
    with open(MASTER_LIST_FILE, 'w') as f:
        json.dump(st.session_state.master_list, f, indent=2)

def load_current_inventory():
    """Load current inventory session"""
    if CURRENT_INVENTORY_FILE.exists():
        with open(CURRENT_INVENTORY_FILE, 'r') as f:
            data = json.load(f)
            st.session_state.current_inventory = data.get('inventory', [])
            st.session_state.inventory_date = data.get('date', datetime.now().strftime("%Y-%m-%d"))

def save_current_inventory():
    """Save current inventory session"""
    data = {
        'date': st.session_state.inventory_date,
        'inventory': st.session_state.current_inventory
    }
    with open(CURRENT_INVENTORY_FILE, 'w') as f:
        json.dump(data, f, indent=2)

# Load data on startup
if not st.session_state.master_list:
    load_master_list()
if not st.session_state.current_inventory:
    load_current_inventory()

# Sidebar navigation
st.sidebar.title("🍽️ Kitchen Inventory")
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
    st.title("📦 Take Inventory")
    st.markdown("Enter items as you see them. The app will recognize items and auto-fill details.")
    
    # Search/autocomplete section
    col1, col2 = st.columns([3, 1])
    
    with col1:
        # Create list of item names for autocomplete
        item_names = [item['name'] for item in st.session_state.master_list]
        
        # Text input with autocomplete-like behavior using selectbox
        search_term = st.text_input(
            "Search or add item",
            key="item_search",
            placeholder="Start typing item name..."
        )
        
        # Filter items based on search
        if search_term:
            filtered_items = [name for name in item_names if search_term.lower() in name.lower()]
            
            if filtered_items:
                selected_item_name = st.selectbox(
                    "Select matching item:",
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
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Item", item_data['name'])
            with col2:
                st.metric("Unit", item_data['unit'])
            with col3:
                st.metric("Price per Unit", f"${item_data['price']:.2f}")
            with col4:
                quantity = st.number_input(
                    "Quantity",
                    min_value=0.0,
                    value=0.0,
                    step=0.5,
                    key="quantity_input"
                )
            
            # Check if item already exists in current inventory
            existing_entry = next((inv for inv in st.session_state.current_inventory if inv['name'] == item_data['name']), None)
            
            if existing_entry:
                st.warning(f"⚠️ {item_data['name']} already has {existing_entry['quantity']} {existing_entry['unit']} entered. Add to existing?")
                add_mode = st.radio("Action:", ["Add to existing", "Replace existing"], horizontal=True)
            else:
                add_mode = "new"
            
            if st.button("✅ Add to Inventory", type="primary"):
                if quantity > 0:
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
                    st.rerun()
                else:
                    st.error("Please enter a quantity greater than 0")
        
        else:
            # New item - not in master list
            st.markdown("---")
            st.subheader("Add New Item")
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                new_item_name = st.text_input("Item Name", value=search_term)
            with col2:
                categories = ["Meat", "Seafood", "Fridge", "Freezer", "Dairy", "Dry Storage", "Bar Storage", "Spices", "Chef's Office", "Produce"]
                new_category = st.selectbox("Category", categories)
            with col3:
                units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
                new_unit = st.selectbox("Unit", units)
            with col4:
                new_quantity = st.number_input("Quantity", min_value=0.0, value=0.0, step=0.5)
            
            st.info("💡 Price will be added later before export")
            
            if st.button("➕ Add New Item to Inventory", type="primary"):
                if new_item_name and new_quantity > 0:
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
    st.title("📋 Review & Edit Inventory")
    
    if not st.session_state.current_inventory:
        st.info("No inventory entries yet. Go to 'Take Inventory' to start.")
    else:
        # Group by category
        df = pd.DataFrame(st.session_state.current_inventory)
        
        # Show items missing prices
        missing_prices = df[df['price'] == 0.0]
        if len(missing_prices) > 0:
            st.warning(f"⚠️ {len(missing_prices)} item(s) need pricing before export")
        
        # Display by category
        categories = df['category'].unique()
        
        for category in sorted(categories):
            with st.expander(f"📦 {category}", expanded=True):
                cat_df = df[df['category'] == category].copy()
                
                for idx, row in cat_df.iterrows():
                    col1, col2, col3, col4, col5, col6 = st.columns([3, 1, 1, 1, 1, 1])
                    
                    with col1:
                        st.write(f"**{row['name']}**")
                    with col2:
                        new_qty = st.number_input(
                            "Qty",
                            value=float(row['quantity']),
                            min_value=0.0,
                            step=0.5,
                            key=f"edit_qty_{idx}"
                        )
                    with col3:
                        st.write(row['unit'])
                    with col4:
                        st.write(f"${row['price']:.2f}")
                    with col5:
                        st.write(f"${row['extended_price']:.2f}")
                    with col6:
                        if st.button("🗑️", key=f"delete_{idx}"):
                            st.session_state.current_inventory.pop(idx)
                            save_current_inventory()
                            st.rerun()
                    
                    # Update quantity if changed
                    if new_qty != row['quantity']:
                        st.session_state.current_inventory[idx]['quantity'] = new_qty
                        st.session_state.current_inventory[idx]['extended_price'] = new_qty * row['price']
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
    st.title("✅ Complete & Export")
    
    if not st.session_state.current_inventory:
        st.info("No inventory to export. Go to 'Take Inventory' to start.")
    else:
        df = pd.DataFrame(st.session_state.current_inventory)
        
        # Check for missing prices
        missing_prices = df[df['price'] == 0.0]
        
        if len(missing_prices) > 0:
            st.subheader("💰 Add Missing Prices")
            st.warning(f"{len(missing_prices)} item(s) need pricing")
            
            for idx, row in missing_prices.iterrows():
                col1, col2, col3 = st.columns([2, 1, 1])
                
                with col1:
                    st.write(f"**{row['name']}** ({row['quantity']} {row['unit']})")
                with col2:
                    new_price = st.number_input(
                        f"Price per {row['unit']}",
                        min_value=0.0,
                        value=0.0,
                        step=0.01,
                        key=f"price_{idx}"
                    )
                with col3:
                    if st.button("Update", key=f"update_price_{idx}"):
                        st.session_state.current_inventory[idx]['price'] = new_price
                        st.session_state.current_inventory[idx]['extended_price'] = new_price * row['quantity']
                        
                        # Update master list too
                        master_item = next((item for item in st.session_state.master_list if item['name'] == row['name']), None)
                        if master_item:
                            master_item['price'] = new_price
                            save_master_list()
                        
                        save_current_inventory()
                        st.rerun()
            
            st.markdown("---")
        
        # Preview
        st.subheader("📊 Export Preview")
        
        # Group by category and calculate totals
        categories = df.groupby('category').agg({
            'extended_price': 'sum'
        }).sort_index()
        
        for category, row in categories.iterrows():
            st.write(f"**{category}:** ${row['extended_price']:.2f}")
        
        st.markdown("---")
        grand_total = df['extended_price'].sum()
        st.metric("**Grand Total**", f"${grand_total:.2f}")
        
        # Export button
        if len(missing_prices) == 0:
            st.markdown("---")
            st.subheader("📥 Export to Excel")
            
            if st.button("Export Inventory to Excel", type="primary"):
                st.info("Export functionality will be implemented next. This will create a formatted Excel file.")
                # TODO: Implement Excel export with formatting
        else:
            st.info("Complete pricing above before exporting")

# ============================================================================
# PAGE 4: MASTER LIST
# ============================================================================
elif page == "Master List":
    st.title("📚 Master Item List")
    
    tab1, tab2 = st.tabs(["View/Edit Items", "Add New Item"])
    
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
                    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                    
                    with col1:
                        new_name = st.text_input("Name", value=row['name'], key=f"name_{idx}")
                    with col2:
                        categories = ["Meat", "Seafood", "Fridge", "Freezer", "Dairy", "Dry Storage", "Bar Storage", "Spices", "Chef's Office", "Produce"]
                        cat_idx = categories.index(row['category']) if row['category'] in categories else 0
                        new_category = st.selectbox("Category", categories, index=cat_idx, key=f"cat_{idx}")
                    with col3:
                        units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
                        unit_idx = units.index(row['unit']) if row['unit'] in units else 0
                        new_unit = st.selectbox("Unit", units, index=unit_idx, key=f"unit_{idx}")
                    with col4:
                        new_price = st.number_input("Price", value=float(row['price']), step=0.01, key=f"mprice_{idx}")
                    
                    col_save, col_delete = st.columns([1, 1])
                    with col_save:
                        if st.button("Save Changes", key=f"save_{idx}"):
                            st.session_state.master_list[idx] = {
                                'name': new_name,
                                'category': new_category,
                                'unit': new_unit,
                                'price': new_price
                            }
                            save_master_list()
                            st.success("Saved!")
                            st.rerun()
                    with col_delete:
                        if st.button("Delete Item", key=f"del_{idx}"):
                            st.session_state.master_list.pop(idx)
                            save_master_list()
                            st.rerun()
        else:
            st.info("No items in master list yet")
    
    with tab2:
        st.subheader("Add New Item to Master List")
        
        col1, col2 = st.columns(2)
        with col1:
            add_name = st.text_input("Item Name")
            categories = ["Meat", "Seafood", "Fridge", "Freezer", "Dairy", "Dry Storage", "Bar Storage", "Spices", "Chef's Office", "Produce"]
            add_category = st.selectbox("Category", categories)
        with col2:
            units = ["cases", "pounds", "each", "gallons", "quarts", "ounces", "boxes"]
            add_unit = st.selectbox("Unit", units)
            add_price = st.number_input("Price per Unit", min_value=0.0, step=0.01)
        
        if st.button("Add to Master List", type="primary"):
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

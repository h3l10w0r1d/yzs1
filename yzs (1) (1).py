# bot.py

import os
import json
import telebot
from telebot import types
import matplotlib.pyplot as plt
from io import BytesIO, StringIO
from datetime import datetime, timedelta
import pandas as pd
import csv
import re

# Replace 'YOUR_BOT_TOKEN' with your actual bot token from BotFather
BOT_TOKEN = '7430770962:AAFTOd_CEtV6L-SEctZgsuQPgFdI0DRc2xI'

bot = telebot.TeleBot(BOT_TOKEN)

# List of admin user IDs
ADMIN_IDS = [993193446, 1832319312, 1414110313, 405507011]  # Replace with your actual admin user IDs

# Define currency
CURRENCY = 'USD'

# Data file paths
PRODUCTS_FILE = 'products.json'
SALES_FILE = 'sales.json'
USER_DATA_FILE = 'user_data.json'

def escape_markdown(text):
    escape_chars = r'\_*[]()~`>#+-=|{}.!'
    return re.sub(r'([%s])' % re.escape(escape_chars), r'\\\1', text)

class Product:
    def __init__(self, name, kind, size, color, quantity, price, description, image_id=None):
        self.name = name
        self.kind = kind
        self.size = size
        self.color = color
        self.quantity = quantity
        self.price = price
        self.description = description
        self.image_id = image_id  # Telegram file ID for the image

    def to_dict(self):
        return {
            'name': self.name,
            'kind': self.kind,
            'size': self.size,
            'color': self.color,
            'quantity': self.quantity,
            'price': self.price,
            'description': self.description,
            'image_id': self.image_id
        }

    @staticmethod
    def from_dict(data):
        return Product(
            name=data['name'],
            kind=data['kind'],
            size=data['size'],
            color=data['color'],
            quantity=data['quantity'],
            price=data['price'],
            description=data['description'],
            image_id=data.get('image_id')
        )

    def to_client_str(self):
        return (
            f"*{escape_markdown(self.name)}*\n"
            f"Kind: {escape_markdown(self.kind)}\n"
            f"Size: {escape_markdown(self.size)}\n"
            f"Color: {escape_markdown(self.color)}\n"
            f"Price: ${self.price}\n"
            f"Description: {escape_markdown(self.description)}"
        )

    def to_admin_str(self):
        return (
            f"*{escape_markdown(self.name)}*\n"
            f"Kind: {escape_markdown(self.kind)}\n"
            f"Size: {escape_markdown(self.size)}\n"
            f"Color: {escape_markdown(self.color)}\n"
            f"Quantity: {self.quantity}\n"
            f"Price: ${self.price}\n"
            f"Description: {escape_markdown(self.description)}"
        )

class ClothingBot:
    def __init__(self, bot):
        self.bot = bot
        self.setup_handlers()
        self.initialize_products()
        self.new_product_data = {}
        self.export_data_requests = {}
        self.user_order_data = {}
        self.categories = set()
        self.analytics_requests = {}  # To track analytics requests

    def setup_handlers(self):
        @self.bot.message_handler(commands=['start'])
        def handle_start(message):
            if self.is_admin(message.from_user.id):
                markup = self.admin_main_menu()
                self.bot.send_message(
                    message.chat.id,
                    "Welcome, Admin! How can I assist you today?",
                    reply_markup=markup
                )
            else:
                markup = self.client_main_menu()
                self.bot.send_message(
                    message.chat.id,
                    "Welcome to our clothing store! How can I assist you today?",
                    reply_markup=markup
                )

        @self.bot.message_handler(func=lambda message: True, content_types=['text', 'photo'])
        def handle_message(message):
            user_id = message.from_user.id
            if self.is_admin(user_id):
                self.handle_admin_commands(message)
            else:
                self.handle_client_commands(message)

        @self.bot.callback_query_handler(func=lambda call: True)
        def callback_query(call):
            if call.data.startswith('buy_'):
                self.start_purchase(call)
            elif call.data.startswith('category_'):
                self.show_products_by_category(call)
            elif call.data.startswith('edit_'):
                self.edit_product_step1(call)
            elif call.data.startswith('delete_'):
                self.delete_product_step(call)
            elif call.data.startswith('order_'):
                self.manage_order(call)
            elif call.data.startswith('confirm_order_'):
                self.confirm_order_action(call)
            elif call.data.startswith('reject_order_'):
                self.reject_order_prompt(call)
            elif call.data.startswith('refund_order_'):
                self.refund_order(call)
            elif call.data.startswith('move_shipping_'):
                self.move_to_shipping(call)
            elif call.data.startswith('move_finished_'):
                self.move_to_finished(call)
            else:
                self.bot.answer_callback_query(call.id, "Unknown action.")

    def is_admin(self, user_id):
        return user_id in ADMIN_IDS

    # Admin menu and commands
    def admin_main_menu(self):
        markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
        btn_catalog = types.KeyboardButton('View Catalog')
        btn_shop = types.KeyboardButton('Shop')  # Added Shop button for admin
        btn_orders = types.KeyboardButton('Orders')  # New Orders button
        btn_add = types.KeyboardButton('Add Product')
        btn_edit = types.KeyboardButton('Edit Product')
        btn_delete = types.KeyboardButton('Delete Product')
        btn_analytics = types.KeyboardButton('Analytics')
        btn_export = types.KeyboardButton('Export Data')
        btn_info = types.KeyboardButton('Information')
        btn_support = types.KeyboardButton('Support')
        markup.add(btn_catalog, btn_shop, btn_orders, btn_add, btn_edit, btn_delete, btn_analytics, btn_export, btn_info, btn_support)
        return markup

    def handle_admin_commands(self, message):
        if message.text == 'View Catalog':
            self.show_categories(message)
        elif message.text == 'Shop':
            self.shop(message)
        elif message.text == 'Orders':
            self.show_all_orders(message)
        elif message.text == 'Add Product':
            self.add_product(message)
        elif message.text == 'Edit Product':
            self.edit_product(message)
        elif message.text == 'Delete Product':
            self.delete_product(message)
        elif message.text == 'Analytics':
            self.analytics_requests[message.chat.id] = {}
            self.bot.send_message(
                message.chat.id,
                "Please enter the date range for analytics in the following format:\nYYYY-MM-DD to YYYY-MM-DD\nExample: 2024-01-01 to 2024-12-31"
            )
        elif message.text == 'Export Data':
            self.export_data_prompt(message)
        elif message.text == 'Information':
            self.information(message)
        elif message.text == 'Support':
            self.support(message)
        else:
            if message.chat.id in self.export_data_requests:
                self.handle_export_date_range(message)
            elif message.chat.id in self.analytics_requests:
                self.handle_analytics_date_range(message)
            else:
                self.bot.send_message(
                    message.chat.id,
                    "Please select an option from the admin menu.",
                    reply_markup=self.admin_main_menu()
                )

    # Client menu and commands
    def client_main_menu(self):
        markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
        btn_catalog = types.KeyboardButton('View Catalog')
        btn_shop = types.KeyboardButton('Shop')
        btn_info = types.KeyboardButton('Information')
        btn_support = types.KeyboardButton('Support')
        markup.add(btn_catalog, btn_shop, btn_info, btn_support)
        return markup

    def handle_client_commands(self, message):
        if message.text == 'View Catalog':
            self.show_categories(message)
        elif message.text == 'Shop':
            self.shop(message)
        elif message.text == 'Information':
            self.information(message)
        elif message.text == 'Support':
            self.support(message)
        else:
            if message.chat.id in self.user_order_data:
                self.collect_user_info(message)
            else:
                self.bot.send_message(
                    message.chat.id,
                    "Please select an option from the menu.",
                    reply_markup=self.client_main_menu()
                )

    # Initialize products and categories
    def initialize_products(self):
        if not os.path.exists(PRODUCTS_FILE):
            # Sample products
            product1 = Product(
                name='Classic T-Shirt',
                kind='T-Shirt',
                size='M',
                color='White',
                quantity=100,
                price=25.00,
                description='A comfortable classic tee made from organic cotton.',
                image_id=None
            )
            product2 = Product(
                name='Denim Jeans',
                kind='Jeans',
                size='32',
                color='Blue',
                quantity=50,
                price=50.00,
                description='Stylish denim jeans with a slim fit design.',
                image_id=None
            )
            self.save_products([product1, product2])
        self.load_categories()

    def save_products(self, products):
        with open(PRODUCTS_FILE, 'w', encoding='utf-8') as f:
            json.dump([product.to_dict() for product in products], f, indent=4, ensure_ascii=False)
        self.load_categories()

    def load_products(self):
        if os.path.exists(PRODUCTS_FILE):
            with open(PRODUCTS_FILE, 'r', encoding='utf-8') as f:
                try:
                    products_data = json.load(f)
                except json.JSONDecodeError:
                    products_data = []
                return [Product.from_dict(data) for data in products_data]
        else:
            return []

    def get_products(self):
        return self.load_products()

    def load_categories(self):
        products = self.get_products()
        self.categories = set(product.kind for product in products)

    # Show categories
    def show_categories(self, message):
        if not self.categories:
            self.bot.send_message(message.chat.id, "No categories available.")
            return
        markup = types.InlineKeyboardMarkup()
        for category in sorted(self.categories):
            btn = types.InlineKeyboardButton(
                text=category,
                callback_data=f"category_{category}"
            )
            markup.add(btn)
        self.bot.send_message(
            message.chat.id,
            "Please choose a category:",
            reply_markup=markup
        )

    # Show products by category
    def show_products_by_category(self, call):
        category = call.data[9:]  # Remove 'category_' prefix
        products = [p for p in self.get_products() if p.kind == category]
        if not products:
            self.bot.send_message(call.message.chat.id, "No products available in this category.")
            return
        for product in products:
            markup = types.InlineKeyboardMarkup()
            btn_buy = types.InlineKeyboardButton(
                text=f"Buy for ${product.price}",
                callback_data=f"buy_{product.name}"
            )
            markup.add(btn_buy)
            if product.image_id:
                self.bot.send_photo(
                    call.message.chat.id,
                    product.image_id,
                    caption=product.to_client_str(),
                    reply_markup=markup,
                    parse_mode='Markdown'
                )
            else:
                self.bot.send_message(
                    call.message.chat.id,
                    product.to_client_str(),
                    reply_markup=markup,
                    parse_mode='Markdown'
                )

    # Add product methods
    def add_product(self, message):
        self.new_product_data[message.chat.id] = {}
        self.bot.send_message(
            message.chat.id,
            "Please enter the product details in the following format:\n"
            "Name,Kind,Size,Color,Quantity,Price,Description\n"
            "*If any field contains commas, enclose it in double quotes.*",
            parse_mode='Markdown'
        )
        self.bot.register_next_step_handler(message, self.add_product_step)

    def add_product_step(self, message):
        try:
            f = StringIO(message.text)
            reader = csv.reader(f, delimiter=',', quotechar='"')
            data = next(reader)
            if len(data) != 7:
                raise ValueError("Incorrect number of fields.")
            product_data = {
                'name': data[0].strip(),
                'kind': data[1].strip(),
                'size': data[2].strip(),
                'color': data[3].strip(),
                'quantity': int(data[4].strip()),
                'price': float(data[5].strip()),
                'description': data[6].strip(),
                'image_id': None
            }
            self.new_product_data[message.chat.id] = product_data
            self.bot.send_message(message.chat.id, "Please send a photo of the product.")
            self.bot.register_next_step_handler(message, self.add_product_image_step)
        except Exception as e:
            self.bot.send_message(message.chat.id, f"Error adding product: {e}")

    def add_product_image_step(self, message):
        if message.content_type == 'photo':
            image_id = message.photo[-1].file_id
            self.new_product_data[message.chat.id]['image_id'] = image_id
            product = Product(**self.new_product_data[message.chat.id])
            products = self.get_products()
            products.append(product)
            self.save_products(products)
            self.bot.send_message(message.chat.id, "Product added successfully!")
            del self.new_product_data[message.chat.id]
        else:
            self.bot.send_message(message.chat.id, "Please send a valid photo of the product.")
            self.bot.register_next_step_handler(message, self.add_product_image_step)

    # Edit product methods
    def edit_product(self, message):
        products = self.get_products()
        if not products:
            self.bot.send_message(message.chat.id, "No products available to edit.")
            return
        markup = types.InlineKeyboardMarkup()
        for index, product in enumerate(products):
            btn_edit = types.InlineKeyboardButton(
                text=f"Edit {product.name}",
                callback_data=f"edit_{index}"
            )
            markup.add(btn_edit)
        self.bot.send_message(
            message.chat.id,
            "Select a product to edit:",
            reply_markup=markup
        )

    def edit_product_step1(self, call):
        try:
            index = int(call.data[5:])
            products = self.get_products()
            if index >= len(products):
                self.bot.answer_callback_query(call.id, "Product not found.")
                return
            self.bot.send_message(
                call.message.chat.id,
                f"Editing *{escape_markdown(products[index].name)}*. Please enter the new details in the following format:\n"
                "Name,Kind,Size,Color,Quantity,Price,Description\n"
                "*If any field contains commas, enclose it in double quotes.*",
                parse_mode='Markdown'
            )
            self.bot.register_next_step_handler(call.message, self.edit_product_step2, index)
        except Exception as e:
            self.bot.send_message(call.message.chat.id, f"Error: {e}")

    def edit_product_step2(self, message, index):
        try:
            f = StringIO(message.text)
            reader = csv.reader(f, delimiter=',', quotechar='"')
            data = next(reader)
            if len(data) != 7:
                raise ValueError("Incorrect number of fields.")
            products = self.get_products()
            products[index].name = data[0].strip()
            products[index].kind = data[1].strip()
            products[index].size = data[2].strip()
            products[index].color = data[3].strip()
            products[index].quantity = int(data[4].strip())
            products[index].price = float(data[5].strip())
            products[index].description = data[6].strip()
            self.bot.send_message(message.chat.id, "Do you want to update the product image? (yes/no)", parse_mode='Markdown')
            self.bot.register_next_step_handler(message, self.edit_product_image_step, index, products)
        except Exception as e:
            self.bot.send_message(message.chat.id, f"Error updating product: {e}")

    def edit_product_image_step(self, message, index, products):
        if message.text.lower() == 'yes':
            self.bot.send_message(message.chat.id, "Please send the new product image.")
            self.bot.register_next_step_handler(message, self.edit_product_image_update, index, products)
        elif message.text.lower() == 'no':
            self.save_products(products)
            self.bot.send_message(message.chat.id, "Product updated successfully!")
        else:
            self.bot.send_message(message.chat.id, "Please reply with 'yes' or 'no'.")
            self.bot.register_next_step_handler(message, self.edit_product_image_step, index, products)

    def edit_product_image_update(self, message, index, products):
        if message.content_type == 'photo':
            image_id = message.photo[-1].file_id
            products[index].image_id = image_id
            self.save_products(products)
            self.bot.send_message(message.chat.id, "Product updated successfully!")
        else:
            self.bot.send_message(message.chat.id, "Please send a valid photo.")
            self.bot.register_next_step_handler(message, self.edit_product_image_update, index, products)

    # Delete product methods
    def delete_product(self, message):
        products = self.get_products()
        if not products:
            self.bot.send_message(message.chat.id, "No products available to delete.")
            return
        markup = types.InlineKeyboardMarkup()
        for index, product in enumerate(products):
            btn_delete = types.InlineKeyboardButton(
                text=f"Delete {product.name}",
                callback_data=f"delete_{index}"
            )
            markup.add(btn_delete)
        self.bot.send_message(
            message.chat.id,
            "Select a product to delete:",
            reply_markup=markup
        )

    def delete_product_step(self, call):
        try:
            index = int(call.data[7:])
            products = self.get_products()
            if index >= len(products):
                self.bot.answer_callback_query(call.id, "Product not found.")
                return
            product_name = products[index].name
            del products[index]
            self.save_products(products)
            self.bot.send_message(call.message.chat.id, f"Product '{product_name}' deleted successfully!")
        except Exception as e:
            self.bot.send_message(call.message.chat.id, f"Error deleting product: {e}")

    # Shop functionality
    def shop(self, message):
        self.show_categories(message)

    # Purchase process
    def start_purchase(self, call):
        product_name = call.data[4:]
        products = self.get_products()
        product = next((p for p in products if p.name == product_name), None)
        if product:
            if product.quantity <= 0:
                self.bot.send_message(call.message.chat.id, "Sorry, this product is out of stock.")
                return
            self.user_order_data[call.message.chat.id] = {'product': product, 'user_id': call.from_user.id}
            self.bot.send_message(
                call.message.chat.id,
                "Please enter your *name*:",
                parse_mode='Markdown'
            )
            self.bot.register_next_step_handler(call.message, self.collect_user_info)
        else:
            self.bot.answer_callback_query(call.id, "Product not found.")

    # Collect user information
    def collect_user_info(self, message):
        chat_id = message.chat.id
        if chat_id not in self.user_order_data:
            # Unexpected flow
            self.bot.send_message(chat_id, "Please start the order process again.", reply_markup=self.client_main_menu())
            return

        if 'name' not in self.user_order_data[chat_id]:
            self.user_order_data[chat_id]['name'] = message.text.strip()
            self.bot.send_message(chat_id, "Please enter your *surname*:", parse_mode='Markdown')
            self.bot.register_next_step_handler(message, self.collect_user_info)
        elif 'surname' not in self.user_order_data[chat_id]:
            self.user_order_data[chat_id]['surname'] = message.text.strip()
            self.bot.send_message(chat_id, "Please enter your *email address*:", parse_mode='Markdown')
            self.bot.register_next_step_handler(message, self.collect_user_info)
        elif 'email' not in self.user_order_data[chat_id]:
            self.user_order_data[chat_id]['email'] = message.text.strip()
            self.bot.send_message(chat_id, "Please enter your *phone number* (or type 'skip'):", parse_mode='Markdown')
            self.bot.register_next_step_handler(message, self.collect_user_info)
        elif 'phone' not in self.user_order_data[chat_id]:
            phone = message.text.strip()
            if phone.lower() == 'skip':
                self.user_order_data[chat_id]['phone'] = 'Not provided'
            else:
                self.user_order_data[chat_id]['phone'] = phone
            self.bot.send_message(chat_id, "Please enter your *delivery address*:", parse_mode='Markdown')
            self.bot.register_next_step_handler(message, self.collect_user_info)
        elif 'address' not in self.user_order_data[chat_id]:
            self.user_order_data[chat_id]['address'] = message.text.strip()
            self.confirm_order(message)

    # Confirm order
    def confirm_order(self, message):
        chat_id = message.chat.id
        order = self.user_order_data[chat_id]
        product = order['product']

        # Check product availability
        if product.quantity <= 0:
            self.bot.send_message(chat_id, "Sorry, this product is out of stock.")
            del self.user_order_data[chat_id]
            return

        # Decrease product quantity
        products = self.get_products()
        for p in products:
            if p.name == product.name:
                p.quantity -= 1
                break
        self.save_products(products)

        # Log the sale
        self.log_sale(product)

        # Save user data with user_id and order_id
        self.save_user_data(order, chat_id)

        # Send order confirmation to user
        self.bot.send_message(
            chat_id,
            f"✅ *Order Confirmed!*\n\n"
            f"Thank you for purchasing *{escape_markdown(product.name)}*!\n"
            f"We have received your order and it is pending confirmation.\n\n"
            f"🔍 *Order Details:*\n"
            f"👤 Name: {escape_markdown(order['name'])} {escape_markdown(order['surname'])}\n"
            f"📧 Email: {escape_markdown(order['email'])}\n"
            f"📞 Phone: {escape_markdown(order['phone'])}\n"
            f"🏠 Address: {escape_markdown(order['address'])}\n"
            f"🛍 Product: {escape_markdown(product.name)}\n"
            f"💰 Price: ${product.price}\n",
            parse_mode='Markdown'
        )

        # Send order details to admins with options to Confirm or Reject
        self.notify_admins(order, chat_id)

        # Clear user order data
        del self.user_order_data[chat_id]

    # Save user data
    def save_user_data(self, order, chat_id):
        user_data = {
            'order_id': self.get_next_order_id(),
            'user_id': chat_id,  # Using chat_id as user_id
            'name': order['name'],
            'surname': order['surname'],
            'email': order['email'],
            'phone': order['phone'],
            'address': order['address'],
            'product': order['product'].name,
            'price': order['product'].price,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': 'Pending',
            'admin_message': ''
        }
        # Load existing user data
        if os.path.exists(USER_DATA_FILE):
            with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    data = []
        else:
            data = []
        # Add new user data
        data.append(user_data)
        # Save updated data
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def get_next_order_id(self):
        if not os.path.exists(USER_DATA_FILE):
            return 1
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = []
        if not data:
            return 1
        order_ids = [order['order_id'] for order in data if 'order_id' in order]
        if not order_ids:
            return 1
        return max(order_ids) + 1

    # Notify admins with options to Confirm or Reject
    def notify_admins(self, order, chat_id):
        if 'order_id' not in order:
            self.bot.send_message(
                chat_id,
                "⚠️ *Malformed Order Detected*\nThis order lacks an 'order_id' and cannot be processed.",
                parse_mode='Markdown'
            )
            return

        # Escape special Markdown characters in user data
        name = escape_markdown(order['name'])
        surname = escape_markdown(order['surname'])
        email = escape_markdown(order['email'])
        phone = escape_markdown(order['phone'])
        address = escape_markdown(order['address'])
        product_name = escape_markdown(order['product'].name)
        date = escape_markdown(order['date'])

        order_details = (
            f"📦 *New Order Received*\n\n"
            f"🆔 *Order ID*: {order['order_id']}\n"
            f"👤 *Name*: {name} {surname}\n"
            f"📧 *Email*: {email}\n"
            f"📞 *Phone*: {phone}\n"
            f"🏠 *Address*: {address}\n"
            f"🛍 *Product*: {product_name}\n"
            f"💰 *Price*: ${order['price']}\n"
            f"🗓 *Date*: {date}\n\n"
            f"Please confirm or reject this order."
        )
        # Add inline buttons for Confirm and Reject
        markup = types.InlineKeyboardMarkup()
        btn_confirm = types.InlineKeyboardButton(
            text="✅ Confirm Order",
            callback_data=f"confirm_order_{order['order_id']}"
        )
        btn_reject = types.InlineKeyboardButton(
            text="❌ Reject Order",
            callback_data=f"reject_order_{order['order_id']}"
        )
        markup.add(btn_confirm, btn_reject)
        for admin_id in ADMIN_IDS:
            self.bot.send_message(
                admin_id,
                order_details,
                reply_markup=markup,
                parse_mode='Markdown'
            )

    # Manage orders
    def show_all_orders(self, message):
        if not os.path.exists(USER_DATA_FILE):
            self.bot.send_message(message.chat.id, "No orders available.")
            return
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        if not orders:
            self.bot.send_message(message.chat.id, "No orders available.")
            return
        # Categorize orders based on status
        categorized_orders = {
            'Pending': [],
            'Confirmed': [],
            'Shipping': [],
            'Finished': [],
            'Rejected': []
        }
        for order in orders:
            status = order.get('status', 'Pending')
            if status in categorized_orders:
                categorized_orders[status].append(order)
            else:
                categorized_orders['Pending'].append(order)  # Default to Pending

        # Send orders by category
        for status, orders_list in categorized_orders.items():
            if orders_list:
                emoji = {
                    'Pending': '📋',
                    'Confirmed': '✅',
                    'Shipping': '🚚',
                    'Finished': '🎉',
                    'Rejected': '❌'
                }.get(status, '📦')
                self.bot.send_message(message.chat.id, f"{emoji} *{status} Orders*:", parse_mode='Markdown')
                for order in orders_list:
                    if 'order_id' in order:
                        markup = types.InlineKeyboardMarkup()
                        callback_data = f"order_{order['order_id']}"
                        btn_manage = types.InlineKeyboardButton(
                            text="Manage Order",
                            callback_data=callback_data
                        )
                        markup.add(btn_manage)
                        
                        # Escape special Markdown characters
                        name = escape_markdown(order['name'])
                        surname = escape_markdown(order['surname'])
                        product = escape_markdown(order['product'])
                        date = escape_markdown(order['date'])
                        
                        order_info = (
                            f"*Order ID*: {order['order_id']}\n"
                            f"👤 *Name*: {name} {surname}\n"
                            f"🛍 *Product*: {product}\n"
                            f"💰 *Price*: ${order['price']}\n"
                            f"🗓 *Date*: {date}"
                        )
                        self.bot.send_message(
                            message.chat.id,
                            order_info,
                            reply_markup=markup,
                            parse_mode='Markdown'
                        )
                    else:
                        # Optionally handle orders without 'order_id'
                        self.bot.send_message(
                            message.chat.id,
                            "⚠️ *Malformed Order Detected*\nThis order lacks an 'order_id' and cannot be managed.",
                            parse_mode='Markdown'
                        )

    # Manage individual order
    def manage_order(self, call):
        order_id = int(call.data.split('_')[1])
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find the order
        order = next((order for order in orders if order.get('order_id') == order_id), None)
        if not order:
            self.bot.send_message(call.message.chat.id, "Order not found.")
            return
        # Show order details with options based on status
        order_details = (
            f"📦 *Order ID*: {order['order_id']}\n"
            f"👤 *Name*: {escape_markdown(order['name'])} {escape_markdown(order['surname'])}\n"
            f"📧 *Email*: {escape_markdown(order['email'])}\n"
            f"📞 *Phone*: {escape_markdown(order['phone'])}\n"
            f"🏠 *Address*: {escape_markdown(order['address'])}\n"
            f"🛍 *Product*: {escape_markdown(order['product'])}\n"
            f"💰 *Price*: ${order['price']}\n"
            f"🗓 *Date*: {escape_markdown(order['date'])}\n"
            f"📄 *Status*: {escape_markdown(order['status'])}\n"
            f"✉️ *Admin Message*: {escape_markdown(order['admin_message']) if order['admin_message'] else 'None'}"
        )
        markup = types.InlineKeyboardMarkup()
        if order['status'] == 'Pending':
            btn_confirm = types.InlineKeyboardButton(
                text="✅ Confirm Order",
                callback_data=f"confirm_order_{order_id}"
            )
            btn_reject = types.InlineKeyboardButton(
                text="❌ Reject Order",
                callback_data=f"reject_order_{order_id}"
            )
            markup.add(btn_confirm, btn_reject)
        elif order['status'] == 'Confirmed':
            btn_move_shipping = types.InlineKeyboardButton(
                text="🚚 Move to Shipping",
                callback_data=f"move_shipping_{order_id}"
            )
            markup.add(btn_move_shipping)
        elif order['status'] == 'Shipping':
            btn_move_finished = types.InlineKeyboardButton(
                text="✅ Mark as Finished",
                callback_data=f"move_finished_{order_id}"
            )
            markup.add(btn_move_finished)
        elif order['status'] == 'Rejected':
            btn_refund = types.InlineKeyboardButton(
                text="💸 Refund Payment",
                callback_data=f"refund_order_{order_id}"
            )
            markup.add(btn_refund)
        elif order['status'] == 'Finished':
            btn_no_action = types.InlineKeyboardButton(
                text="✔️ No Actions Available",
                callback_data="no_action"
            )
            markup.add(btn_no_action)
        self.bot.send_message(
            call.message.chat.id,
            order_details,
            reply_markup=markup,
            parse_mode='Markdown'
        )

    # Confirm order action
    def confirm_order_action(self, call):
        order_id = int(call.data.split('_')[2])
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find and update the order
        order_found = False
        for order in orders:
            if order.get('order_id') == order_id:
                if order.get('status') != 'Pending':
                    self.bot.send_message(call.message.chat.id, "Only pending orders can be confirmed.")
                    return
                order['status'] = 'Confirmed'
                order_found = True
                break
        if not order_found:
            self.bot.send_message(call.message.chat.id, "Order not found or already processed.")
            return
        # Save orders
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(orders, f, indent=4, ensure_ascii=False)
        # Notify user
        self.bot.send_message(
            order['user_id'],
            f"✅ Your order *{order_id}* has been confirmed and is now being processed.",
            parse_mode='Markdown'
        )
        # Notify admin
        self.bot.send_message(call.message.chat.id, f"Order {order_id} has been confirmed.")

    # Reject order prompt
    def reject_order_prompt(self, call):
        order_id = int(call.data.split('_')[2])
        # Store the order_id and action in a temporary dictionary
        self.analytics_requests[call.message.chat.id] = {'order_id': order_id, 'action': 'reject'}
        self.bot.send_message(
            call.message.chat.id,
            f"Please enter a rejection message for Order ID {order_id}:",
            parse_mode='Markdown'
        )
        self.bot.register_next_step_handler(call.message, self.handle_reject_order_message, order_id)

    # Handle rejection message
    def handle_reject_order_message(self, message, order_id):
        rejection_message = escape_markdown(message.text.strip())
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find and update the order
        order_found = False
        for order in orders:
            if order.get('order_id') == order_id:
                if order.get('status') != 'Pending':
                    self.bot.send_message(message.chat.id, "Only pending orders can be rejected.")
                    return
                order['status'] = 'Rejected'
                order['admin_message'] = rejection_message
                order_found = True
                break
        if not order_found:
            self.bot.send_message(message.chat.id, "Order not found or already processed.")
            return
        # Save orders
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(orders, f, indent=4, ensure_ascii=False)
        # Notify user
        self.bot.send_message(
            order['user_id'],
            f"❌ Your order *{order_id}* has been rejected.\n\n*Reason*: {rejection_message}",
            parse_mode='Markdown'
        )
        # Notify admin
        self.bot.send_message(message.chat.id, f"Order {order_id} has been rejected.")

    # Refund order (optional)
    def refund_order(self, call):
        order_id = int(call.data.split('_')[2])
        # Here, implement refund logic if connected to a payment gateway
        # For demonstration, we'll just notify the user
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find and update the order
        order_found = False
        for order in orders:
            if order.get('order_id') == order_id:
                if order.get('status') != 'Rejected':
                    self.bot.send_message(call.message.chat.id, "Only rejected orders can be refunded.")
                    return
                order['status'] = 'Refunded'
                order_found = True
                break
        if not order_found:
            self.bot.send_message(call.message.chat.id, "Order not found or already processed.")
            return
        # Save orders
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(orders, f, indent=4, ensure_ascii=False)
        # Notify user
        self.bot.send_message(
            order['user_id'],
            f"💸 Your payment for order *{order_id}* has been refunded.",
            parse_mode='Markdown'
        )
        # Notify admin
        self.bot.send_message(call.message.chat.id, f"Order {order_id} has been refunded.")

    # Move order to Shipping
    def move_to_shipping(self, call):
        order_id = int(call.data.split('_')[2])
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find and update the order
        order_found = False
        for order in orders:
            if order.get('order_id') == order_id:
                if order.get('status') != 'Confirmed':
                    self.bot.send_message(call.message.chat.id, "Only confirmed orders can be moved to shipping.")
                    return
                order['status'] = 'Shipping'
                order_found = True
                break
        if not order_found:
            self.bot.send_message(call.message.chat.id, "Order not found or already processed.")
            return
        # Save orders
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(orders, f, indent=4, ensure_ascii=False)
        # Notify user
        self.bot.send_message(
            order['user_id'],
            f"🚚 Your order *{order_id}* is now being shipped.",
            parse_mode='Markdown'
        )
        # Notify admin
        self.bot.send_message(call.message.chat.id, f"Order {order_id} has been moved to shipping.")

    # Move order to Finished
    def move_to_finished(self, call):
        order_id = int(call.data.split('_')[2])
        # Load orders
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            try:
                orders = json.load(f)
            except json.JSONDecodeError:
                orders = []
        # Find and update the order
        order_found = False
        for order in orders:
            if order.get('order_id') == order_id:
                if order.get('status') != 'Shipping':
                    self.bot.send_message(call.message.chat.id, "Only shipping orders can be marked as finished.")
                    return
                order['status'] = 'Finished'
                order_found = True
                break
        if not order_found:
            self.bot.send_message(call.message.chat.id, "Order not found or already processed.")
            return
        # Save orders
        with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(orders, f, indent=4, ensure_ascii=False)
        # Notify user
        self.bot.send_message(
            order['user_id'],
            f"🎉 Your order *{order_id}* has been delivered and completed. Thank you for shopping with us!",
            parse_mode='Markdown'
        )
        # Notify admin
        self.bot.send_message(call.message.chat.id, f"Order {order_id} has been marked as finished.")

    # Log sale
    def log_sale(self, product):
        sales_entry = {
            'product': product.name,
            'price': product.price,
            'date': datetime.now().strftime('%Y-%m-%d')
        }
        # Load existing sales data
        if os.path.exists(SALES_FILE):
            with open(SALES_FILE, 'r', encoding='utf-8') as f:
                try:
                    sales_data = json.load(f)
                except json.JSONDecodeError:
                    sales_data = []
        else:
            sales_data = []
        # Add new sale
        sales_data.append(sales_entry)
        # Save updated sales data
        with open(SALES_FILE, 'w', encoding='utf-8') as f:
            json.dump(sales_data, f, indent=4, ensure_ascii=False)

    # Analytics methods
    def handle_analytics_date_range(self, message):
        try:
            date_range = message.text.strip()
            start_date_str, end_date_str = date_range.split('to')
            start_date = datetime.strptime(start_date_str.strip(), '%Y-%m-%d')
            end_date = datetime.strptime(end_date_str.strip(), '%Y-%m-%d')
            self.show_analytics(message.chat.id, start_date, end_date)
        except Exception as e:
            self.bot.send_message(
                message.chat.id,
                f"Error parsing date range. Please enter the date range in the correct format.\nError: {e}"
            )
        finally:
            if message.chat.id in self.analytics_requests:
                del self.analytics_requests[message.chat.id]

    def show_analytics(self, chat_id, start_date, end_date):
        sales_data = self.get_sales_data()
        if not sales_data:
            self.bot.send_message(chat_id, "No sales data available.")
            return

        # Filter sales data based on date range
        filtered_sales = []
        for sale in sales_data:
            sale_date = datetime.strptime(sale['date'], '%Y-%m-%d')
            if start_date <= sale_date <= end_date:
                filtered_sales.append(sale)

        if not filtered_sales:
            self.bot.send_message(chat_id, "No sales data available for the specified date range.")
            return

        # Calculate totals
        total_sold = len(filtered_sales)
        total_revenue = sum(sale['price'] for sale in filtered_sales)

        # Calculate sales per product
        product_sales = {}
        for sale in filtered_sales:
            product_name = sale['product']
            if product_name not in product_sales:
                product_sales[product_name] = {'sold': 0, 'revenue': 0}
            product_sales[product_name]['sold'] += 1
            product_sales[product_name]['revenue'] += sale['price']

        # Generate sales trend graph per product
        products = list(product_sales.keys())
        sold = [product_sales[product]['sold'] for product in products]
        revenue = [product_sales[product]['revenue'] for product in products]

        # Plot graph
        plt.figure(figsize=(10, 6))
        x_pos = range(len(products))
        plt.bar(x_pos, sold, align='center', alpha=0.7, label='Units Sold')
        plt.xlabel('Products')
        plt.ylabel('Units Sold')
        plt.title('Sales by Product')
        plt.xticks(x_pos, products, rotation=45)
        plt.legend()

        # Save graph to buffer
        buffer = BytesIO()
        plt.tight_layout()
        plt.savefig(buffer, format='png')
        buffer.seek(0)
        plt.close()

        # Prepare sales summary text
        sales_summary = ""
        for product in products:
            sales_summary += (
                f"🛍 *Product*: {escape_markdown(product)}\n"
                f"   📦 *Units Sold*: {product_sales[product]['sold']}\n"
                f"   💰 *Revenue*: ${product_sales[product]['revenue']:.2f}\n\n"
            )

        # Send analytics data
        self.bot.send_message(
            chat_id,
            f"📊 *Analytics ({start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')})*\n\n"
            f"📦 *Total Products Sold*: {total_sold}\n"
            f"💵 *Total Revenue*: ${total_revenue:.2f}\n\n"
            f"{sales_summary}",
            parse_mode='Markdown'
        )
        # Send the graph
        self.bot.send_photo(chat_id, photo=buffer)

    def get_sales_data(self):
        if not os.path.exists(SALES_FILE):
            # Provide demo sales data if no sales data exists
            sales_data = self.generate_demo_sales_data()
        else:
            with open(SALES_FILE, 'r', encoding='utf-8') as f:
                try:
                    sales_data = json.load(f)
                except json.JSONDecodeError:
                    sales_data = self.generate_demo_sales_data()
            if not sales_data:
                sales_data = self.generate_demo_sales_data()
        return sales_data

    def generate_demo_sales_data(self):
        # Generate demo sales data for the past 30 days
        demo_data = []
        today = datetime.now()
        products = self.get_products()
        if not products:
            return []
        product_names = [product.name for product in products]
        for i in range(30):
            date = (today - timedelta(days=i)).strftime('%Y-%m-%d')
            product = products[i % len(products)]
            demo_data.append({
                'product': product.name,
                'price': product.price,
                'date': date
            })
        return demo_data

    # Export data methods
    def export_data_prompt(self, message):
        self.export_data_requests[message.chat.id] = {}
        self.bot.send_message(
            message.chat.id,
            "Please enter the date range for export in the following format:\nYYYY-MM-DD to YYYY-MM-DD\nExample: 2024-01-01 to 2024-12-31"
        )

    def handle_export_date_range(self, message):
        try:
            date_range = message.text.strip()
            start_date_str, end_date_str = date_range.split('to')
            start_date = datetime.strptime(start_date_str.strip(), '%Y-%m-%d')
            end_date = datetime.strptime(end_date_str.strip(), '%Y-%m-%d')
            self.export_sales_data(message.chat.id, start_date, end_date)
        except Exception as e:
            self.bot.send_message(
                message.chat.id,
                f"Error parsing date range. Please enter the date range in the correct format.\nError: {e}"
            )
        finally:
            if message.chat.id in self.export_data_requests:
                del self.export_data_requests[message.chat.id]

    def export_sales_data(self, chat_id, start_date, end_date):
        sales_data = self.get_sales_data()
        # Filter sales data based on date range
        filtered_sales = []
        for sale in sales_data:
            sale_date = datetime.strptime(sale['date'], '%Y-%m-%d')
            if start_date <= sale_date <= end_date:
                filtered_sales.append(sale)
        if not filtered_sales:
            self.bot.send_message(chat_id, "No sales data available for the specified date range.")
            return
        # Create DataFrame and export to Excel
        df = pd.DataFrame(filtered_sales)
        excel_buffer = BytesIO()
        df.to_excel(excel_buffer, index=False)
        excel_buffer.seek(0)
        # Send the Excel file
        self.bot.send_document(chat_id, excel_buffer, caption="📄 Here is your sales data export.")
        # Clean up
        excel_buffer.close()

    # Information and support methods
    def information(self, message):
        info_text = (
            "🛍 *About Our Store*\n"
            "We offer a wide range of high-quality clothing items. "
            "Our mission is to provide the best products at affordable prices."
        )
        self.bot.send_message(
            message.chat.id,
            info_text,
            parse_mode='Markdown'
        )

    def support(self, message):
        support_text = (
            "📞 *Customer Support*\n"
            "If you have any questions or need assistance, please contact us at:\n"
            "✉️ Email: support@example.com\n"
            "📱 Phone: +1 (123) 456-7890"
        )
        self.bot.send_message(
            message.chat.id,
            support_text,
            parse_mode='Markdown'
        )

    def run(self):
        print("Bot is polling...")
        self.bot.infinity_polling()

if __name__ == "__main__":
    clothing_bot = ClothingBot(bot)
    clothing_bot.run()

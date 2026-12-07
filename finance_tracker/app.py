"""Personal finance tracker: Flask application factory and routes."""
import csv
import io
import os
import secrets
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, Response, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()
login = LoginManager()
csrf = CSRFProtect()
CATEGORIES = ('Food', 'Travel', 'Bills', 'Entertainment', 'Shopping', 'Health', 'Education', 'Salary', 'Freelance', 'Other')


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    kind = db.Column(db.String(7), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(30), nullable=False)
    occurred_on = db.Column(db.Date, nullable=False, index=True)
    description = db.Column(db.String(200), nullable=False)
    __table_args__ = (db.CheckConstraint('amount_cents > 0'), db.CheckConstraint("kind IN ('income','expense')"))


class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    month = db.Column(db.String(7), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'month'),)


def money_cents(value):
    try:
        amount = Decimal(value)
        if not amount.is_finite() or amount <= 0 or amount > Decimal('999999999.99') or amount != amount.quantize(Decimal('.01')):
            raise ValueError()
        return int(amount * 100)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Enter a positive amount with at most two decimal places.')


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    secret_path = Path(app.instance_path) / '.secret_key'
    secret = os.getenv('SECRET_KEY')
    if not secret:
        if os.getenv('APP_ENV') == 'production':
            raise RuntimeError('Set SECRET_KEY in production.')
        if not secret_path.exists():
            secret_path.write_text(secrets.token_hex(32))
        secret = secret_path.read_text().strip()
    app.config.update(SECRET_KEY=secret, SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL', 'sqlite:///finance.db'),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('APP_ENV') == 'production', MAX_CONTENT_LENGTH=64 * 1024)
    if config:
        app.config.update(config)
    db.init_app(app)
    login.init_app(app)
    login.login_view = 'login_view'
    csrf.init_app(app)
    Migrate(app, db)
    app.jinja_env.filters['money'] = lambda cents: f'{cents / 100:,.2f}'

    @login.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.cli.command('init-db')
    def init_db():
        """Create tables for a fresh installation."""
        db.create_all()
        print('Database initialized.')

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            if len(email) > 254 or len(email.split('@')) != 2 or '.' not in email.split('@')[-1] or any(c.isspace() for c in email) or not email.split('@')[0]:
                flash('Enter a valid email address.', 'danger')
            elif len(password) < 10 or len(password) > 128:
                flash('Use a password between 10 and 128 characters.', 'danger')
            else:
                try:
                    db.session.add(User(email=email, password_hash=generate_password_hash(password)))
                    db.session.commit()
                    flash('Account created. Please sign in.', 'success')
                    return redirect(url_for('login_view'))
                except IntegrityError:
                    db.session.rollback()
                    flash('An account with this email already exists.', 'danger')
        return render_template('auth.html', registering=True)

    @app.route('/login', methods=['GET', 'POST'])
    def login_view():
        if request.method == 'POST':
            user = db.session.scalar(db.select(User).where(User.email == request.form.get('email', '').strip().lower()))
            if user and check_password_hash(user.password_hash, request.form.get('password', '')):
                login_user(user)
                return redirect(url_for('dashboard'))
            flash('Email or password is incorrect.', 'danger')
        return render_template('auth.html', registering=False)

    @app.post('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('login_view'))

    def owned(transaction_id):
        return db.session.scalar(db.select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == current_user.id)) or abort(404)

    def filtered():
        query = db.select(Transaction).where(Transaction.user_id == current_user.id)
        category = request.args.get('category', '')
        kind = request.args.get('kind', '')
        if category:
            query = query.where(Transaction.category == category)
        if kind:
            query = query.where(Transaction.kind == kind)
        for field, op in [('start', 'ge'), ('end', 'le')]:
            raw = request.args.get(field, '')
            if raw:
                try:
                    day = date.fromisoformat(raw)
                except ValueError:
                    abort(400, 'Invalid date filter.')
                query = query.where(Transaction.occurred_on >= day if op == 'ge' else Transaction.occurred_on <= day)
        orders = {'date_desc': Transaction.occurred_on.desc(), 'date_asc': Transaction.occurred_on.asc(),
                  'amount_desc': Transaction.amount_cents.desc(), 'amount_asc': Transaction.amount_cents.asc()}
        return db.session.scalars(query.order_by(orders.get(request.args.get('sort'), Transaction.occurred_on.desc()), Transaction.id.desc())).all()

    @app.get('/')
    @login_required
    def dashboard():
        rows = filtered()
        all_rows = db.session.scalars(db.select(Transaction).where(Transaction.user_id == current_user.id)).all()
        month = request.args.get('month', date.today().strftime('%Y-%m'))
        try:
            if datetime.strptime(month, '%Y-%m').strftime('%Y-%m') != month:
                raise ValueError()
        except ValueError:
            abort(400, 'Invalid summary month.')
        monthly = [t for t in all_rows if t.occurred_on.strftime('%Y-%m') == month]
        income = sum(t.amount_cents for t in monthly if t.kind == 'income')
        spending = sum(t.amount_cents for t in monthly if t.kind == 'expense')
        categories = {}
        trends = {}
        for t in all_rows:
            if t.kind == 'expense':
                key = t.occurred_on.strftime('%Y-%m')
                trends[key] = trends.get(key, 0) + t.amount_cents
        for t in monthly:
            if t.kind == 'expense':
                categories[t.category] = categories.get(t.category, 0) + t.amount_cents
        budget = db.session.scalar(db.select(Budget).where(Budget.user_id == current_user.id, Budget.month == month))
        return render_template('dashboard.html', rows=rows, categories=CATEGORIES, month=month, income=income,
                               spending=spending, budget=budget, breakdown=categories, trends=dict(sorted(trends.items())))

    @app.route('/transactions/new', methods=['GET', 'POST'])
    @app.route('/transactions/<int:transaction_id>/edit', methods=['GET', 'POST'])
    @login_required
    def transaction_form(transaction_id=None):
        item = owned(transaction_id) if transaction_id else None
        if request.method == 'POST':
            try:
                amount = money_cents(request.form.get('amount'))
                kind = request.form.get('kind')
                category = request.form.get('category')
                day = date.fromisoformat(request.form.get('occurred_on', ''))
                description = request.form.get('description', '').strip()
                if kind not in ('income', 'expense') or category not in CATEGORIES or not 1 <= len(description) <= 200:
                    raise ValueError('Choose a type and category, and enter a description (1-200 characters).')
                if item is None:
                    item = Transaction(user_id=current_user.id)
                    db.session.add(item)
                item.amount_cents, item.kind, item.category = amount, kind, category
                item.occurred_on, item.description = day, description
                db.session.commit()
                flash('Transaction saved.', 'success')
                return redirect(url_for('dashboard'))
            except ValueError as error:
                db.session.rollback()
                flash(str(error) or 'Enter a valid date.', 'danger')
        return render_template('transaction.html', item=item, categories=CATEGORIES, today=date.today().isoformat())

    @app.post('/transactions/<int:transaction_id>/delete')
    @login_required
    def delete_transaction(transaction_id):
        db.session.delete(owned(transaction_id))
        db.session.commit()
        flash('Transaction deleted.', 'success')
        return redirect(url_for('dashboard'))

    @app.post('/budget')
    @login_required
    def save_budget():
        month = request.form.get('month', '')
        try:
            if datetime.strptime(month, '%Y-%m').strftime('%Y-%m') != month:
                raise ValueError('Choose a valid month.')
            amount = money_cents(request.form.get('amount'))
            budget = db.session.scalar(db.select(Budget).where(Budget.user_id == current_user.id, Budget.month == month))
            if budget is None:
                budget = Budget(user_id=current_user.id, month=month)
                db.session.add(budget)
            budget.amount_cents = amount
            db.session.commit()
            flash('Monthly budget saved.', 'success')
        except ValueError as error:
            db.session.rollback()
            flash(str(error), 'danger')
            return redirect(url_for('dashboard'))
        return redirect(url_for('dashboard', month=month))

    @app.get('/export.csv')
    @login_required
    def export_csv():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Date', 'Type', 'Category', 'Description', 'Amount (INR)'])
        for t in filtered():
            # Prevent spreadsheet formula execution when opening an exported description.
            description = t.description
            if description.lstrip().startswith(('=', '+', '-', '@')) or description.startswith(('\t', '\r', '\n')):
                description = "'" + description
            writer.writerow([t.occurred_on, t.kind, t.category, description, f'{t.amount_cents / 100:.2f}'])
        return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=transactions.csv'})

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        app.logger.exception('Database operation failed')
        return render_template('error.html', message='The database operation failed. Please try again.'), 500

    @app.errorhandler(400)
    @app.errorhandler(404)
    def request_error(error):
        return render_template('error.html', message=error.description), error.code

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=5000)

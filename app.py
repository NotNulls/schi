from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, InstructorProfile, Booking, Review, Message
from config import Config
from datetime import datetime, date, time
from werkzeug.security import check_password_hash
import os

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Bitte melden Sie sich an, um diese Seite zu sehen.'
login_manager.login_message_category = 'info'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Routes
@app.route('/')
def index():
    instructors = InstructorProfile.query.filter_by(is_available=True).limit(6).all()
    return render_template('index.html', instructors=instructors, countries=Config.COUNTRIES)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            # Check if user exists
            if User.query.filter_by(email=request.form['email']).first():
                flash('Diese E-Mail-Adresse ist bereits registriert.', 'error')
                return redirect(url_for('register'))

            if User.query.filter_by(username=request.form['username']).first():
                flash('Dieser Benutzername ist bereits vergeben.', 'error')
                return redirect(url_for('register'))

            # Create user
            user = User(
                email=request.form['email'],
                username=request.form['username'],
                first_name=request.form['first_name'],
                last_name=request.form['last_name'],
                user_type=request.form['user_type'],
                country=request.form['country'],
                city=request.form['city'],
                phone=request.form.get('phone', '')
            )
            user.set_password(request.form['password'])

            db.session.add(user)
            db.session.flush()  # Get user ID before committing

            # If instructor, create instructor profile
            if user.user_type == 'instructor':
                instructor_profile = InstructorProfile(
                    user_id=user.id,
                    hourly_rate=float(request.form['hourly_rate']),
                    experience_years=int(request.form.get('experience_years', 0)),
                    certification=request.form.get('certification', ''),
                    ski_levels=','.join(request.form.getlist('ski_levels')),
                    languages=','.join(request.form.getlist('languages')),
                    bio=request.form.get('bio', ''),
                    ski_resort=request.form.get('ski_resort', '')
                )
                db.session.add(instructor_profile)

            db.session.commit()
            flash('Registrierung erfolgreich! Willkommen bei Schi!', 'success')
            login_user(user)
            return redirect(url_for('dashboard'))

        except Exception as e:
            db.session.rollback()
            flash(f'Fehler bei der Registrierung: {str(e)}', 'error')
            return redirect(url_for('register'))

    return render_template('register.html',
                           countries=Config.COUNTRIES,
                           ski_levels=Config.SKI_LEVELS,
                           languages=Config.LANGUAGES)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()

        if user and user.check_password(request.form['password']):
            login_user(user, remember=request.form.get('remember', False))
            next_page = request.args.get('next')
            flash('Erfolgreich angemeldet!', 'success')
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Ungültige E-Mail oder Passwort.', 'error')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Sie wurden erfolgreich abgemeldet.', 'info')
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.user_type == 'student':
        # Get upcoming and past bookings
        upcoming_bookings = Booking.query.filter_by(
            student_id=current_user.id
        ).filter(Booking.date >= date.today()).order_by(Booking.date).limit(5).all()

        past_bookings = Booking.query.filter_by(
            student_id=current_user.id
        ).filter(Booking.date < date.today()).order_by(Booking.date.desc()).limit(5).all()

        return render_template('dashboard_student.html',
                               upcoming_bookings=upcoming_bookings,
                               past_bookings=past_bookings)
    else:
        # Instructor dashboard
        profile = InstructorProfile.query.filter_by(user_id=current_user.id).first()
        upcoming_lessons = Booking.query.filter_by(
            instructor_id=profile.id
        ).filter(Booking.date >= date.today()).order_by(Booking.date).limit(5).all()

        return render_template('dashboard_instructor.html',
                               profile=profile,
                               upcoming_lessons=upcoming_lessons)


@app.route('/search')
def search():
    country = request.args.get('country', '')
    resort = request.args.get('resort', '')
    level = request.args.get('level', '')
    max_price = request.args.get('max_price', '')

    query = InstructorProfile.query.filter_by(is_available=True)

    if country:
        # Join with User to filter by country
        query = query.join(User).filter(User.country == country)

    if resort:
        query = query.filter(InstructorProfile.ski_resort.ilike(f'%{resort}%'))

    if level:
        query = query.filter(InstructorProfile.ski_levels.contains(level))

    if max_price:
        query = query.filter(InstructorProfile.hourly_rate <= float(max_price))

    instructors = query.all()

    return render_template('search.html',
                           instructors=instructors,
                           countries=Config.COUNTRIES,
                           ski_levels=Config.SKI_LEVELS)


@app.route('/instructor/<int:id>')
def instructor_profile(id):
    instructor = InstructorProfile.query.get_or_404(id)
    reviews = Review.query.filter_by(instructor_id=id).order_by(Review.created_at.desc()).limit(10).all()
    return render_template('instructor_profile.html',
                           instructor=instructor,
                           reviews=reviews)


@app.route('/api/book', methods=['POST'])
@login_required
def book_lesson():
    if current_user.user_type != 'student':
        return jsonify({'error': 'Nur Studenten können Unterricht buchen'}), 403

    data = request.json
    try:
        booking = Booking(
            student_id=current_user.id,
            instructor_id=data['instructor_id'],
            date=datetime.strptime(data['date'], '%Y-%m-%d').date(),
            time_start=datetime.strptime(data['time_start'], '%H:%M').time(),
            time_end=datetime.strptime(data['time_end'], '%H:%M').time(),
            notes=data.get('notes', '')
        )
        db.session.add(booking)
        db.session.commit()

        return jsonify({'success': True, 'booking_id': booking.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@app.route('/api/messages', methods=['GET', 'POST'])
@login_required
def messages():
    if request.method == 'POST':
        data = request.json
        message = Message(
            sender_id=current_user.id,
            receiver_id=data['receiver_id'],
            content=data['content']
        )
        db.session.add(message)
        db.session.commit()
        return jsonify({'success': True})

    # Get conversations
    received = Message.query.filter_by(receiver_id=current_user.id).order_by(Message.created_at.desc()).all()
    sent = Message.query.filter_by(sender_id=current_user.id).order_by(Message.created_at.desc()).all()

    return jsonify({
        'received': [{'id': m.id, 'sender': m.sender.username, 'content': m.content, 'date': m.created_at.isoformat()}
                     for m in received],
        'sent': [{'id': m.id, 'receiver': m.receiver.username, 'content': m.content, 'date': m.created_at.isoformat()}
                 for m in sent]
    })


# Create tables
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
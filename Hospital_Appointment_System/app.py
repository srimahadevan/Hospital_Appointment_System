from flask import Flask, render_template, request, redirect, url_for, session, flash
from models import db, User, Doctor, Appointment
import pandas as pd
import joblib
import os
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

app = Flask(__name__)
app.secret_key = 'hospital_secret_key_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hospital.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# ── Train & load ML model ────────────────────────────────────────────────────
def train_model():
    df = pd.read_csv('D:\DOWNLOAD\Hospital_Appointment_System\Hospital_Appointment_System\hospital_dataset.csv')
    df['Gender'] = df['Gender'].map({'M': 1, 'F': 0})
    df['No-show'] = df['No-show'].map({'Yes': 1, 'No': 0})
    features = ['Gender', 'Age', 'Scholarship', 'Hipertension',
                'Diabetes', 'Alcoholism', 'SMS_received']
    X = df[features]
    y = df['No-show']
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42)
    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_train, y_train)
    joblib.dump(clf, 'noshow_model.pkl')
    return clf

if os.path.exists('noshow_model.pkl'):
    model = joblib.load('noshow_model.pkl')
else:
    model = train_model()

# ── Init DB ──────────────────────────────────────────────────────────────────
with app.app_context():
    db.create_all()
    if not Doctor.query.first():
        doctors = [
            Doctor(name='Dr. Priya Sharma',   specialization='Cardiology'),
            Doctor(name='Dr. Arjun Mehta',    specialization='Orthopedics'),
            Doctor(name='Dr. Sunita Rao',     specialization='Neurology'),
            Doctor(name='Dr. Vikram Patel',   specialization='General Medicine'),
            Doctor(name='Dr. Anitha Krishnan',specialization='Pediatrics'),
        ]
        db.session.add_all(doctors)
        db.session.commit()

# ── Helper ───────────────────────────────────────────────────────────────────
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ── Routes ───────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name     = request.form['name']
        email    = request.form['email']
        password = request.form['password']
        phone    = request.form['phone']
        age      = request.form['age']
        gender   = request.form['gender']

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register'))

        user = User(name=name, email=email, phone=phone,
                    age=int(age), gender=gender)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session['user_id']   = user.id
            session['user_name'] = user.name
            session['is_admin']  = user.is_admin
            flash(f'Welcome, {user.name}!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user = User.query.get(session['user_id'])
    appointments = Appointment.query.filter_by(user_id=user.id)\
                               .order_by(Appointment.date.desc()).all()
    return render_template('dashboard.html', user=user,
                           appointments=appointments)

@app.route('/book', methods=['GET', 'POST'])
@login_required
def book():
    doctors = Doctor.query.all()
    if request.method == 'POST':
        doctor_id = int(request.form['doctor_id'])
        date      = request.form['date']
        time      = request.form['time']
        reason    = request.form['reason']
        appt = Appointment(user_id=session['user_id'],
                           doctor_id=doctor_id,
                           date=date, time=time, reason=reason)
        db.session.add(appt)
        db.session.commit()
        flash('Appointment booked successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('book.html', doctors=doctors)

@app.route('/cancel/<int:appt_id>')
@login_required
def cancel(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    if appt.user_id != session['user_id'] and not session.get('is_admin'):
        flash('Unauthorized.', 'danger')
        return redirect(url_for('dashboard'))
    appt.status = 'Cancelled'
    db.session.commit()
    flash('Appointment cancelled.', 'info')
    return redirect(url_for('dashboard'))

@app.route('/analytics')
@login_required
def analytics():
    df = pd.read_csv('hospital_dataset.csv')
    df = df[df['Age'] >= 0]  # remove the one -1 age outlier

    total_records = len(df)
    male_count    = len(df[df['Gender'] == 'M'])
    female_count  = len(df[df['Gender'] == 'F'])
    avg_age       = round(df['Age'].mean(), 2)
    attended      = len(df[df['No-show'] == 'No'])
    no_show       = len(df[df['No-show'] == 'Yes'])
    attend_pct    = round(attended / total_records * 100, 1)
    noshow_pct    = round(no_show  / total_records * 100, 1)

    # Condition counts
    scholarship_count  = int(df['Scholarship'].sum())
    hipertension_count = int(df['Hipertension'].sum())
    diabetes_count     = int(df['Diabetes'].sum())
    alcoholism_count   = int(df['Alcoholism'].sum())
    sms_count          = int(df['SMS_received'].sum())

    # Age group distribution
    bins   = [0, 10, 20, 30, 40, 50, 60, 70, 80, 120]
    labels = ['0-10','11-20','21-30','31-40','41-50','51-60','61-70','71-80','80+']
    df['AgeGroup'] = pd.cut(df['Age'], bins=bins, labels=labels, right=True)
    age_groups = df['AgeGroup'].value_counts().sort_index()
    age_labels = age_groups.index.tolist()
    age_values = age_groups.values.tolist()

    # Top 5 neighbourhoods by no-show
    top_nb = (df[df['No-show'] == 'Yes']['Neighbourhood']
              .value_counts().head(5))
    nb_labels = top_nb.index.tolist()
    nb_values = top_nb.values.tolist()

    return render_template('analytics.html',
        total_records=total_records,
        male_count=male_count, female_count=female_count,
        avg_age=avg_age, attended=attended, no_show=no_show,
        attend_pct=attend_pct, noshow_pct=noshow_pct,
        scholarship_count=scholarship_count,
        hipertension_count=hipertension_count,
        diabetes_count=diabetes_count,
        alcoholism_count=alcoholism_count,
        sms_count=sms_count,
        age_labels=age_labels, age_values=age_values,
        nb_labels=nb_labels, nb_values=nb_values)

@app.route('/predict', methods=['GET', 'POST'])
@login_required
def predict():
    prediction = ''
    pred_class  = ''
    if request.method == 'POST':
        data = [[
            int(request.form['gender']),
            int(request.form['age']),
            int(request.form['scholarship']),
            int(request.form['hipertension']),
            int(request.form['diabetes']),
            int(request.form['alcoholism']),
            int(request.form['sms'])
        ]]
        result = model.predict(data)
        if result[0] == 1:
            prediction = 'Likely To Miss Appointment ⚠️'
            pred_class  = 'danger'
        else:
            prediction = 'Likely To Attend ✅'
            pred_class  = 'success'
    return render_template('predict.html',
                           prediction=prediction, pred_class=pred_class)

@app.route('/admin')
@login_required
def admin():
    if not session.get('is_admin'):
        flash('Admin access only.', 'danger')
        return redirect(url_for('dashboard'))
    users        = User.query.all()
    doctors      = Doctor.query.all()
    appointments = Appointment.query.order_by(Appointment.date.desc()).all()
    return render_template('admin.html', users=users,
                           doctors=doctors, appointments=appointments)

if __name__ == '__main__':
    app.run(debug=True)

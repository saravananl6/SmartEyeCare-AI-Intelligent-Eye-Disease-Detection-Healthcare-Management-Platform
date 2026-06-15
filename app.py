import os
import torch
import torchvision.transforms as transforms
import torchvision.models as models
import torch.nn as nn
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from io import BytesIO
import base64
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from config import Config
from models import db, User, Prediction, Appointment, Document
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt


app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Create database tables
with app.app_context():
    db.create_all()
    
    # Create admin user if not exists
    admin = User.query.filter_by(email='admin@smarteyecare.com').first()
    if not admin:
        admin = User(
            email='admin@smarteyecare.com',
            name='Admin',
            user_type='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

# Load the model
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = models.alexnet(pretrained=False)
model.classifier[6] = nn.Linear(model.classifier[6].in_features, 6)  # 6 classes
model.load_state_dict(torch.load('model/retina_alexnet_state.pth', map_location=device))
model.eval()
model.to(device)

# Class names
class_names = ['cataract', 'diabetic_retinopathy', 'glaucoma', 'normal', 'redness', 'wrinkles']

# Disease information
disease_info = {
    'cataract': {
        'explanation': 'A cataract is a clouding of the lens in the eye which leads to a decrease in vision. Cataracts often develop slowly and can affect one or both eyes.',
        'recommendation': 'Consult an ophthalmologist for proper diagnosis. Treatment may include stronger lighting, eyeglasses, or surgery if the cataract progresses and significantly affects vision.'
    },
    'diabetic_retinopathy': {
        'explanation': 'Diabetic retinopathy is a diabetes complication that affects eyes. It\'s caused by damage to the blood vessels of the light-sensitive tissue at the back of the eye (retina).',
        'recommendation': 'Control blood sugar levels, blood pressure, and cholesterol. Regular eye exams are crucial. Treatment may include laser treatment, injections, or surgery depending on the severity.'
    },
    'glaucoma': {
        'explanation': 'Glaucoma is a group of eye conditions that damage the optic nerve, the health of which is vital for good vision. This damage is often caused by abnormally high pressure in your eye.',
        'recommendation': 'Regular eye exams are important for early detection. Treatment may include prescription eye drops, oral medications, laser treatment, or surgery to lower eye pressure.'
    },
    'normal': {
        'explanation': 'Your eye appears to be normal with no signs of the conditions we screen for. Continue to maintain regular eye check-ups.',
        'recommendation': 'Continue with regular eye examinations every 1-2 years, or as recommended by your eye care professional. Maintain a healthy lifestyle to protect your vision.'
    },
    'redness': {
        'explanation': 'Eye redness can be caused by many conditions, including dry eyes, allergies, infections, or eye strain. It occurs when tiny blood vessels on the surface of the eye become swollen.',
        'recommendation': 'Try over-the-counter artificial tears. Avoid rubbing your eyes. If redness persists or is accompanied by pain or vision changes, consult an eye care professional.'
    },
    'wrinkles': {
        'explanation': 'Wrinkles around the eyes are a natural part of aging. They can also be caused by sun exposure, smoking, and repeated facial expressions.',
        'recommendation': 'Protect your eyes from sun exposure with sunglasses. Use moisturizers and consider treatments like retinoids. For cosmetic concerns, consult a dermatologist.'
    }
}

# Image transforms
transform = transforms.Compose([
    transforms.Resize((227, 227)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.user_type == 'patient':
            return redirect(url_for('patient_dashboard'))
        elif current_user.user_type == 'doctor':
            return redirect(url_for('doctor_dashboard'))
        else:
            return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('Login successful!', 'success')
            
            if user.user_type == 'patient':
                return redirect(url_for('patient_dashboard'))
            elif user.user_type == 'doctor':
                return redirect(url_for('doctor_dashboard'))
            else:
                return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('auth/login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        location = request.form.get('location')
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email already exists', 'danger')
            return redirect(url_for('register'))
        
        new_user = User(
            name=name,
            email=email,
            phone=phone,
            location=location,
            user_type='patient'
        )
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register.html')

@app.route('/register_doctor', methods=['GET', 'POST'])
def register_doctor():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone = request.form.get('phone')
        location = request.form.get('location')
        specialist = request.form.get('specialist')
        clinic_name = request.form.get('clinic_name')
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email already exists', 'danger')
            return redirect(url_for('register_doctor'))
        
        new_user = User(
            name=name,
            email=email,
            phone=phone,
            location=location,
            specialist=specialist,
            clinic_name=clinic_name,
            user_type='doctor'
        )
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register_doctor.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

# Patient routes


@app.route('/patient/dashboard')
@login_required
def patient_dashboard():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Get recent predictions
    recent_predictions = Prediction.query.filter_by(patient_id=current_user.id).order_by(Prediction.timestamp.desc()).limit(3).all()
    
    # Get upcoming appointments
    upcoming_appointments = Appointment.query.filter_by(
        patient_id=current_user.id, 
        status='accepted'
    ).filter(Appointment.date >= datetime.now().date()).order_by(Appointment.date).all()
    
    # Pass current date to the template
    current_date = datetime.now().date()
    
    return render_template('patient/dashboard.html', 
                          recent_predictions=recent_predictions,
                          upcoming_appointments=upcoming_appointments,
                          current_date=current_date)





@app.route('/patient/prediction', methods=['GET', 'POST'])
@login_required
def patient_prediction():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        if 'image' not in request.files:
            flash('No file part', 'danger')
            return redirect(request.url)
        
        file = request.files['image']
        if file.filename == '':
            flash('No image selected', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            filename = f"{timestamp}_{filename}"
            
            # Create directory if it doesn't exist
            predictions_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'predictions')
            os.makedirs(predictions_dir, exist_ok=True)
            
            # Save the full path in the database
            filepath = os.path.join('predictions', filename)
            full_filepath = os.path.join(app.config['UPLOAD_FOLDER'], filepath)
            file.save(full_filepath)
            
            # Make prediction
            image = Image.open(full_filepath).convert('RGB')
            input_tensor = transform(image).unsqueeze(0).to(device)
            
            with torch.no_grad():
                outputs = model(input_tensor)
                _, predicted = torch.max(outputs, 1)
                predicted_class = class_names[predicted.item()]
            
            # Save prediction to database
            prediction = Prediction(
                patient_id=current_user.id,
                image_path=filepath,  # Save relative path
                predicted_class=predicted_class,
                explanation=disease_info[predicted_class]['explanation'],
                recommendation=disease_info[predicted_class]['recommendation']
            )
            db.session.add(prediction)
            db.session.commit()
            
            # Get recommended doctors
            if predicted_class in ['cataract', 'diabetic_retinopathy', 'glaucoma']:
                recommended_doctors = User.query.filter_by(
                    user_type='doctor', 
                    specialist=predicted_class,
                    available=True
                ).all()
            elif predicted_class in ['redness', 'wrinkles']:
                recommended_doctors = User.query.filter_by(
                    user_type='doctor',
                    available=True
                ).all()
            else:
                recommended_doctors = []
            
            return render_template('patient/prediction_result.html',
                                  prediction=prediction,
                                  recommended_doctors=recommended_doctors)
        else:
            flash('Invalid file type', 'danger')
    
    return render_template('patient/prediction.html')

@app.route('/patient/prediction_history')
@login_required
def patient_prediction_history():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    predictions = Prediction.query.filter_by(patient_id=current_user.id).order_by(Prediction.timestamp.desc()).all()
    return render_template('patient/prediction_history.html', predictions=predictions)

@app.route('/patient/doctors')
@login_required
def patient_doctors():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctors = User.query.filter_by(user_type='doctor').all()
    return render_template('patient/doctors.html', doctors=doctors)



@app.route('/patient/book_appointment/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
def patient_book_appointment(doctor_id):
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = User.query.get_or_404(doctor_id)
    if doctor.user_type != 'doctor':
        flash('Invalid doctor', 'danger')
        return redirect(url_for('patient_doctors'))
    
    if request.method == 'POST':
        date_str = request.form.get('date')
        date = datetime.strptime(date_str, '%Y-%m-%d').date()
        
        # Check if appointment already exists
        existing_appointment = Appointment.query.filter_by(
            patient_id=current_user.id,
            doctor_id=doctor_id,
            date=date
        ).first()
        
        if existing_appointment:
            flash('You already have an appointment with this doctor on this date', 'warning')
        else:
            appointment = Appointment(
                patient_id=current_user.id,
                doctor_id=doctor_id,
                date=date
            )
            db.session.add(appointment)
            db.session.commit()
            flash('Appointment request sent successfully', 'success')
            return redirect(url_for('patient_appointments'))
    
    # Pass current date to the template
    current_date = datetime.now().strftime('%Y-%m-%d')
    return render_template('patient/book_appointment.html', doctor=doctor, current_date=current_date)

@app.route('/patient/appointments')
@login_required
def patient_appointments():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    appointments = Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.date.desc()).all()
    current_date = datetime.now().date()
    return render_template('patient/appointments.html', appointments=appointments, current_date=current_date)





@app.route('/patient/documents', methods=['GET', 'POST'])
@login_required
def patient_documents():
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        if 'document' not in request.files:
            flash('No file part', 'danger')
            return redirect(request.url)
        
        file = request.files['document']
        if file.filename == '':
            flash('No file selected', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            filename = f"{timestamp}_{filename}"
            
            # Create directory if it doesn't exist
            documents_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'documents')
            os.makedirs(documents_dir, exist_ok=True)
            
            # Save the full path in the database
            filepath = os.path.join('documents', filename)
            full_filepath = os.path.join(app.config['UPLOAD_FOLDER'], filepath)
            file.save(full_filepath)
            
            document = Document(
                patient_id=current_user.id,
                filename=filename,
                file_path=filepath  # Save relative path
            )
            db.session.add(document)
            db.session.commit()
            
            flash('Document uploaded successfully', 'success')
        else:
            flash('Invalid file type', 'danger')
    
    documents = Document.query.filter_by(patient_id=current_user.id).order_by(Document.timestamp.desc()).all()
    return render_template('patient/documents.html', documents=documents)




@app.route('/patient/prediction_detail/<int:prediction_id>')
@login_required
def patient_prediction_detail(prediction_id):
    if current_user.user_type != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    prediction = Prediction.query.get_or_404(prediction_id)
    if prediction.patient_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    return render_template('patient/prediction_detail.html', prediction=prediction)


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    directory = os.path.join(app.config['UPLOAD_FOLDER'], os.path.dirname(filename))
    return send_from_directory(directory, os.path.basename(filename))

# Doctor routes
@app.route('/doctor/dashboard')
@login_required
def doctor_dashboard():
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Get recent patients with predictions
    recent_patients = db.session.query(User, Prediction).join(
        Prediction, User.id == Prediction.patient_id
    ).order_by(Prediction.timestamp.desc()).limit(5).all()
    
    # Get pending appointments
    pending_appointments = Appointment.query.filter_by(
        doctor_id=current_user.id,
        status='pending'
    ).order_by(Appointment.date).all()
    
    return render_template('doctor/dashboard.html',
                          recent_patients=recent_patients,
                          pending_appointments=pending_appointments)

@app.route('/doctor/patients')
@login_required
def doctor_patients():
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patients = User.query.filter_by(user_type='patient').all()
    return render_template('doctor/patients.html', patients=patients)

@app.route('/doctor/patient_details/<int:patient_id>')
@login_required
def doctor_patient_details(patient_id):
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.user_type != 'patient':
        flash('Invalid patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    predictions = Prediction.query.filter_by(patient_id=patient_id).order_by(Prediction.timestamp.desc()).all()
    documents = Document.query.filter_by(patient_id=patient_id).order_by(Document.timestamp.desc()).all()
    
    # Check if doctor has accepted any appointment from this patient
    has_accepted_appointment = Appointment.query.filter_by(
        doctor_id=current_user.id,
        patient_id=patient_id,
        status='accepted'
    ).first() is not None
    
    return render_template('doctor/patient_details.html',
                          patient=patient,
                          predictions=predictions,
                          documents=documents,
                          has_accepted_appointment=has_accepted_appointment)

@app.route('/doctor/appointments')
@login_required
def doctor_appointments():
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    appointments = Appointment.query.filter_by(doctor_id=current_user.id).order_by(Appointment.date.desc()).all()
    return render_template('doctor/appointments.html', appointments=appointments)

@app.route('/doctor/update_appointment/<int:appointment_id>/<string:status>')
@login_required
def doctor_update_appointment(appointment_id, status):
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    appointment = Appointment.query.get_or_404(appointment_id)
    if appointment.doctor_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('doctor_appointments'))
    
    if status in ['accepted', 'rejected']:
        appointment.status = status
        db.session.commit()
        flash(f'Appointment {status}', 'success')
    
    return redirect(url_for('doctor_appointments'))

@app.route('/doctor/availability', methods=['GET', 'POST'])
@login_required
def doctor_availability():
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        available = 'available' in request.form
        current_user.available = available
        db.session.commit()
        flash(f'Availability updated to {"Available" if available else "Not Available"}', 'success')
    
    return render_template('doctor/availability.html')



@app.route('/doctor/patient_predictions/<int:patient_id>')
@login_required
def doctor_patient_predictions(patient_id):
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.user_type != 'patient':
        flash('Invalid patient', 'danger')
        return redirect(url_for('doctor_patients'))
    
    predictions = Prediction.query.filter_by(patient_id=patient_id).order_by(Prediction.timestamp.desc()).all()
    
    return render_template('doctor/patient_predictions.html', patient=patient, predictions=predictions)



@app.route('/doctor/prediction_detail/<int:prediction_id>')
@login_required
def doctor_prediction_detail(prediction_id):
    if current_user.user_type != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    prediction = Prediction.query.get_or_404(prediction_id)
    
    return render_template('doctor/prediction_detail.html', prediction=prediction)



# Admin routes
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Get statistics
    patient_count = User.query.filter_by(user_type='patient').count()
    doctor_count = User.query.filter_by(user_type='doctor').count()
    prediction_count = Prediction.query.count()
    appointment_count = Appointment.query.count()
    
    # Get recent predictions
    recent_predictions = Prediction.query.order_by(Prediction.timestamp.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                          patient_count=patient_count,
                          doctor_count=doctor_count,
                          prediction_count=prediction_count,
                          appointment_count=appointment_count,
                          recent_predictions=recent_predictions)

@app.route('/admin/patients')
@login_required
def admin_patients():
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patients = User.query.filter_by(user_type='patient').all()
    return render_template('admin/patients.html', patients=patients)

@app.route('/admin/doctors')
@login_required
def admin_doctors():
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctors = User.query.filter_by(user_type='doctor').all()
    return render_template('admin/doctors.html', doctors=doctors)

@app.route('/admin/predictions')
@login_required
def admin_predictions():
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    predictions = Prediction.query.order_by(Prediction.timestamp.desc()).all()
    return render_template('admin/predictions.html', predictions=predictions)

@app.route('/admin/analytics')
@login_required
def admin_analytics():
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    # Disease distribution
    disease_counts = db.session.query(
        Prediction.predicted_class, 
        db.func.count(Prediction.id)
    ).group_by(Prediction.predicted_class).all()
    
    disease_labels = [item[0] for item in disease_counts]
    disease_values = [item[1] for item in disease_counts]
    
    # Create pie chart
    plt.figure(figsize=(10, 6))
    plt.pie(disease_values, labels=disease_labels, autopct='%1.1f%%')
    plt.title('Disease Distribution')
    plt.axis('equal')
    
    # Save to BytesIO
    img = BytesIO()
    plt.savefig(img, format='png')
    img.seek(0)
    disease_chart = base64.b64encode(img.getvalue()).decode('utf-8')
    plt.close()
    
    # Patient location distribution
    location_counts = db.session.query(
        User.location, 
        db.func.count(User.id)
    ).filter_by(user_type='patient').group_by(User.location).all()
    
    location_labels = [item[0] for item in location_counts if item[0]]
    location_values = [item[1] for item in location_counts if item[0]]
    
    # Create bar chart
    plt.figure(figsize=(10, 6))
    plt.bar(location_labels, location_values)
    plt.title('Patient Location Distribution')
    plt.xlabel('Location')
    plt.ylabel('Number of Patients')
    plt.xticks(rotation=45)
    
    # Save to BytesIO
    img = BytesIO()
    plt.savefig(img, format='png')
    img.seek(0)
    location_chart = base64.b64encode(img.getvalue()).decode('utf-8')
    plt.close()
    
    return render_template('admin/analytics.html',
                          disease_chart=disease_chart,
                          location_chart=location_chart)



@app.route('/admin/patient_details/<int:patient_id>')
@login_required
def admin_patient_details(patient_id):
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = User.query.get_or_404(patient_id)
    if patient.user_type != 'patient':
        flash('Invalid patient', 'danger')
        return redirect(url_for('admin_patients'))
    
    predictions = Prediction.query.filter_by(patient_id=patient_id).order_by(Prediction.timestamp.desc()).all()
    documents = Document.query.filter_by(patient_id=patient_id).order_by(Document.timestamp.desc()).all()
    
    return render_template('admin/patient_details.html',
                          patient=patient,
                          predictions=predictions,
                          documents=documents)



@app.route('/admin/doctor_details/<int:doctor_id>')
@login_required
def admin_doctor_details(doctor_id):
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = User.query.get_or_404(doctor_id)
    if doctor.user_type != 'doctor':
        flash('Invalid doctor', 'danger')
        return redirect(url_for('admin_doctors'))
    
    # Get appointments for this doctor
    appointments = Appointment.query.filter_by(doctor_id=doctor_id).order_by(Appointment.date.desc()).all()
    
    return render_template('admin/doctor_details.html',
                          doctor=doctor,
                          appointments=appointments)



@app.route('/admin/prediction_detail/<int:prediction_id>')
@login_required
def admin_prediction_detail(prediction_id):
    if current_user.user_type != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    prediction = Prediction.query.get_or_404(prediction_id)
    
    return render_template('admin/prediction_detail.html', prediction=prediction)

if __name__ == '__main__':
    app.run(debug=True)
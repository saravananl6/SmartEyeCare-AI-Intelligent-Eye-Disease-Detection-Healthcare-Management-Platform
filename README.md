Project Overview

SmartEyeCare AI is an intelligent healthcare platform developed to assist in the early detection of common eye diseases using deep learning.

Patients can upload retinal or eye images, and the system automatically classifies medical conditions such as cataract, glaucoma, diabetic retinopathy, redness, and wrinkles. Based on the prediction, the platform provides medical explanations, treatment recommendations, and specialist doctor recommendations.

The application also supports appointment scheduling, patient record management, document uploads, doctor dashboards, and healthcare analytics.

User Modules
👨‍⚕️ Patient Module
Registration & Login
Disease Prediction
Prediction History
Medical Record Upload
Doctor Search
Appointment Booking
Consultation Management
Personal Dashboard
🩺 Doctor Module
Doctor Registration
Patient Monitoring
Appointment Management
Prediction Review
Patient Document Access
Availability Management
Clinical Dashboard
🏥 Admin Module
User Management
Doctor Management
Patient Monitoring
Prediction Analytics
Healthcare Statistics
Disease Trend Analysis
System Monitoring
AI Disease Detection Module

The Deep Learning model detects:

Disease
Cataract
Diabetic Retinopathy
Glaucoma
Eye Redness
Eye Wrinkles
Normal Eye

Total Classes:

6 Eye Health Categories

Technologies Used
Backend
Python
Flask
Deep Learning
PyTorch
AlexNet CNN
Image Processing
Pillow (PIL)
TorchVision
Database
SQLite
SQLAlchemy ORM
Authentication
Flask Login
Password Hashing
Visualization
Matplotlib
Pandas
Frontend
HTML5
CSS3
JavaScript
Jinja2
AI Workflow
Step 1: Eye Image Upload

Patient uploads eye image.

Eye Image
↓
Flask Application

Step 2: Image Preprocessing

Operations:

Resize (227×227)
Tensor Conversion
Normalization

Image
↓
Preprocessing
↓
Tensor

Step 3: Deep Learning Analysis

Tensor
↓
AlexNet CNN
↓
Feature Extraction

Step 4: Disease Classification

CNN Features
↓
Fully Connected Layers
↓
Disease Prediction

Step 5: Diagnosis Report

Generated Results:

Predicted Disease
Medical Explanation
Confidence-Based Classification
Treatment Recommendations
Step 6: Specialist Recommendation

Based on disease:

Disease	Specialist
Cataract	Ophthalmologist
Glaucoma	Eye Specialist
Diabetic Retinopathy	Retina Specialist
Step 7: Appointment Booking

Patient
↓
Doctor Selection
↓
Appointment Request
↓
Approval Process

Step 8: Healthcare Analytics

Admin dashboard generates:

Disease Distribution
Patient Demographics
Location Analytics
Prediction Statistics
Key Features
AI Eye Disease Prediction
Retinal Image Classification
Automated Diagnosis Support
Disease Recommendation Engine
Healthcare Management
Patient Profiles
Medical History
Health Record Storage
Doctor Consultation
Appointment System
Online Booking
Approval Workflow
Schedule Tracking
Analytics Dashboard
Disease Statistics
Geographic Analysis
Healthcare Trends

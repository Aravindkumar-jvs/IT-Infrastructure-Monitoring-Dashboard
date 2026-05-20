# from flask import Flask, render_template
# import psutil
# import platform
# import socket
# import time

# app = Flask(__name__)

# # Get System Information
# def get_system_data():

#     cpu_usage = psutil.cpu_percent(interval=1)

#     ram = psutil.virtual_memory()
#     ram_usage = ram.percent

#     disk = psutil.disk_usage('/')
#     disk_usage = disk.percent

#     boot_time = time.strftime(
#         "%Y-%m-%d %H:%M:%S",
#         time.localtime(psutil.boot_time())
#     )

#     hostname = socket.gethostname()

#     os_name = platform.system()

#     return {
#         "cpu": cpu_usage,
#         "ram": ram_usage,
#         "disk": disk_usage,
#         "boot_time": boot_time,
#         "hostname": hostname,
#         "os": os_name
#     }

# @app.route('/')

# def dashboard():

#     system_data = get_system_data()

#     return render_template(
#         'index.html',
#         data=system_data
#     )

# if __name__ == '__main__':
#     app.run(debug=True)

# from flask import Flask, render_template
# from flask_sqlalchemy import SQLAlchemy
# import psutil
# import platform
# import socket
# import time
# from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
import psutil
import platform
import socket
import time
from datetime import datetime, timedelta
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os

app = Flask(__name__)
app.secret_key = "admin123"

# DATABASE CONFIGURATION
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///system_logs.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------------- DATABASE MODEL ---------------- #

class SystemLog(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    cpu = db.Column(db.Float)

    ram = db.Column(db.Float)

    disk = db.Column(db.Float)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ---------------- INCIDENT TABLE ---------------- #

class Incident(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    incident_id = db.Column(db.String(20))

    issue = db.Column(db.String(200))

    priority = db.Column(db.String(20))

    status = db.Column(db.String(20))
    
    sla_deadline = db.Column(db.DateTime)

    sla_status = db.Column(db.String(20))

    created_at = db.Column(
        db.DateTime,
        default=datetime.now
    )
# ---------------- USER TABLE ---------------- #

class User(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    username = db.Column(
        db.String(50),
        unique=True
    )

    password = db.Column(
        db.String(50)
    )

    role = db.Column(
        db.String(20)
    )
# ---------------- SLA CALCULATION ---------------- #

def calculate_sla(priority):

    now = datetime.utcnow()

    if priority == "Low":

        return now + timedelta(hours=24)

    elif priority == "Medium":

        return now + timedelta(hours=8)

    elif priority == "High":

        return now + timedelta(hours=2)

    elif priority == "Critical":

        return now + timedelta(minutes=30)

    return now + timedelta(hours=24)
# ---------------- CREATE DATABASE ---------------- #

with app.app_context():

    db.create_all()

    # Default Admin
    if not User.query.filter_by(
        username='admin'
    ).first():

        admin = User(

            username='admin',

            password='admin123',

            role='Admin'
        )

        db.session.add(admin)

    # Default Engineer
    if not User.query.filter_by(
        username='engineer'
    ).first():

        engineer = User(

            username='engineer',

            password='engineer123',

            role='Engineer'
        )

        db.session.add(engineer)

    # Default Viewer
    if not User.query.filter_by(
        username='viewer'
    ).first():

        viewer = User(

            username='viewer',

            password='viewer123',

            role='Viewer'
        )

        db.session.add(viewer)

    db.session.commit()

# ---------------- SYSTEM DATA ---------------- #

def get_system_data():

    cpu_usage = psutil.cpu_percent(interval=1)

    ram = psutil.virtual_memory()
    ram_usage = ram.percent

    disk = psutil.disk_usage('/')
    disk_usage = disk.percent

    boot_time = time.strftime(
        "%d-%m-%Y %I:%M %p",
        time.localtime(psutil.boot_time())
    )

    import platform

    hostname = platform.node()

    os_name = platform.platform()

    # SAVE LOG TO DATABASE
    log = SystemLog(
        cpu=cpu_usage,
        ram=ram_usage,
        disk=disk_usage
    )

    db.session.add(log)
    db.session.commit()

    # ALERTS
    alerts = []
    
    if cpu_usage > 80:
        alerts.append("High CPU Usage!")
        create_incident(
        "High CPU Usage",
        "High"
    )

    if ram_usage > 80:
        alerts.append("High RAM Usage!")
        create_incident(
        "High RAM Usage",
        "High"
    )

    if disk_usage > 90:
        alerts.append("Disk Almost Full!")
        create_incident(
        "Disk Almost Full",
        "Critical"
    )

    return {
        "cpu": cpu_usage,
        "ram": ram_usage,
        "disk": disk_usage,
        "boot_time": boot_time,
        "hostname": hostname,
        "os": os_name,
        "alerts": alerts
    }

# ---------------- AUTO INCIDENT GENERATION ---------------- #

def create_incident(issue, priority):

    # Generate incident number
    count = Incident.query.count() + 1

    incident_number = f"INC{1000 + count}"

    # Prevent duplicate open incidents
    existing = Incident.query.filter_by(
        issue=issue,
        status="Open"
    ).first()

    if not existing:

        incident = Incident(

            incident_id=incident_number,

            issue=issue,

            priority=priority,

            status="Open",

            sla_deadline=calculate_sla(priority),

            sla_status="Within SLA"
        )

        db.session.add(incident)

        db.session.commit()
        
# ---------------- SLA BREACH CHECKER ---------------- #

def check_sla_breach():

    incidents = Incident.query.filter_by(
        status="Open"
    ).all()

    now = datetime.utcnow()

    for incident in incidents:

        if incident.sla_deadline < now:

            incident.sla_status = "Breached"

    db.session.commit()
# ---------------- LOGIN ROUTE ---------------- #

@app.route('/', methods=['GET', 'POST'])

def login():

    if request.method == 'POST':

        username = request.form['username']

        password = request.form['password']

        user = User.query.filter_by(
            username=username,
            password=password
        ).first()

        if user:

            session['user'] = user.username

            session['role'] = user.role

            return redirect(url_for('dashboard'))

    return render_template('login.html')
# ---------------- DASHBOARD ROUTE ---------------- #
def generate_chart():

    # Get latest 10 logs from database
    logs = SystemLog.query.order_by(
        SystemLog.created_at.desc()
    ).limit(10).all()

    # Reverse order for proper graph display
    logs.reverse()

    # Create separate lists
    cpu = [log.cpu for log in logs]

    ram = [log.ram for log in logs]

    disk = [log.disk for log in logs]

    # X-axis labels
    labels = list(range(1, len(logs)+1))

    # Create graph
    plt.figure(figsize=(8,4), facecolor='#1e293b')

    # Plot graph lines
    plt.plot(labels, cpu, label='CPU Usage')

    plt.plot(labels, ram, label='RAM Usage')

    plt.plot(labels, disk, label='Disk Usage')

    # Labels and title
    plt.xlabel(
        "Monitoring Logs",
        color='white'
    )

    plt.ylabel(
        "Usage Percentage",
        color='white'
    )

    plt.title(
        "System Performance Monitoring",
        color='white'
    )

    # Dark background styling
    plt.gca().set_facecolor('#1e293b')

    plt.tick_params(colors='white')

    plt.legend(
        facecolor='#1e293b',
        labelcolor='white'
    )

    # Save graph image path
    chart_path = os.path.join(
        app.root_path,
        'static',
        'charts',
        'performance.png'
    )

    # Save chart
    plt.savefig(chart_path)

    # Close graph
    plt.close()
    
@app.route('/dashboard')

def dashboard():

    system_data = get_system_data()
    check_sla_breach()
    generate_chart()

    logs = SystemLog.query.order_by(
        SystemLog.created_at.desc()
    ).limit(5)

    return render_template(
        'index.html',
        data=system_data,
        logs=logs
    )
    
from flask import send_file

@app.route('/export')

def export_logs():

    logs = SystemLog.query.all()

    data = []

    for log in logs:

        data.append({

            "CPU": log.cpu,

            "RAM": log.ram,

            "Disk": log.disk,

            "Time": log.created_at.strftime(
                '%d-%m-%Y %I:%M %p'
            )
        })

    df = pd.DataFrame(data)

    file_path = "system_logs.csv"

    df.to_csv(file_path, index=False)

    return send_file(

        file_path,

        as_attachment=True
    )

# ---------------- INCIDENT PAGE ---------------- #

@app.route('/incidents')

def incidents():

    if session.get('role') == 'Viewer':

        return "Access Denied!"

    incident_data = Incident.query.order_by(
        Incident.created_at.desc()
    ).all()

    return render_template(
        'incidents.html',
        incidents=incident_data
    )
    
# ---------------- SYSTEM HEALTH API ---------------- #

@app.route('/api/system-health')

def api_system_health():

    system_data = get_system_data()

    return jsonify({

        "cpu_usage": system_data['cpu'],

        "ram_usage": system_data['ram'],

        "disk_usage": system_data['disk'],

        "hostname": system_data['hostname'],

        "operating_system": system_data['os']
    })
    
# ---------------- INCIDENT API ---------------- #

@app.route('/api/incidents')

def api_incidents():

    incidents = Incident.query.all()

    incident_list = []

    for incident in incidents:

        incident_list.append({

            "incident_id": incident.incident_id,

            "issue": incident.issue,

            "priority": incident.priority,

            "status": incident.status,

            "sla_status": incident.sla_status,

            "created_at": incident.created_at
        })

    return jsonify(incident_list)
# ---------------- LOG API ---------------- #

@app.route('/api/logs')

def api_logs():

    logs = SystemLog.query.order_by(
        SystemLog.created_at.desc()
    ).limit(10)

    log_list = []

    for log in logs:

        log_list.append({

            "cpu": log.cpu,

            "ram": log.ram,

            "disk": log.disk,

            "time": log.created_at
        })

    return jsonify(log_list)
    # ---------------- UPDATE INCIDENT STATUS ---------------- #

@app.route('/update-incident/<int:id>/<status>')

def update_incident(id, status):

    incident = Incident.query.get(id)

    if incident:

        incident.status = status

        db.session.commit()

    return redirect(url_for('incidents'))
# ---------------- RUN APP ---------------- #

if __name__ == '__main__':
    app.run(debug=True)
pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        timeout(time: 15, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install dependencies') {
            steps {
                sh 'uv sync --locked --all-groups'
            }
        }

        stage('Django system check') {
            steps {
                dir('Pokedex') {
                    sh 'uv run --locked python manage.py check'
                }
            }
        }

        stage('Unit tests') {
            steps {
                dir('Pokedex') {
                    sh 'uv run --locked python manage.py test dex.tests.unit'
                }
            }
        }

        stage('Integration tests') {
            steps {
                dir('Pokedex') {
                    sh 'uv run --locked python manage.py test dex.tests.integration'
                }
            }
        }

        stage('UI tests (Selenium)') {
            steps {
                dir('Pokedex') {
                    sh 'uv run --locked python manage.py test dex.tests.ui'
                }
            }
        }
    }
}

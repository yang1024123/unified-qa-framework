// unified-qa-framework Jenkins 构建流水线
//
// 前置条件（Jenkins 节点）：
//   1. Python 3.13+ 在 PATH（python --version 可用）
//   2. Allure 命令行在 PATH（allure --version 可用；或安装 Jenkins
//      Allure Plugin 后用工具配置）
//   3. Chrome + 对应版本 ChromeDriver（drivers/chromedriver.exe 已入库时
//      需与节点 Chrome 主版本一致；否则节点自备驱动）
//   4. 节点可访问内网目标系统（10.10.106.250 等网段）
//   5. .env 已在节点上配置（或用 Jenkins Credentials 注入；.env 不入库）
//
// 使用：Jenkins 新建 Pipeline 任务 -> Pipeline script from SCM -> 指向本仓库

pipeline {
    agent any

    parameters {
        choice(name: 'SUITE', choices: ['ui', 'api', 'db', 'visual', 'all'],
               description: '要执行的用例集')
        choice(name: 'PROJECT', choices: ['', 'XH-Esolution', 'DZGK'],
               description: 'Percy 上传的项目（留空不上传快照）')
        string(name: 'PYTEST_ARGS', defaultValue: '',
               description: '额外透传给 pytest 的参数（如 -k login / --headed）')
    }

    environment {
        // 虚拟环境固定放在工作空间内，每次构建复用增量安装
        VENV = "${WORKSPACE}/venv"
    }

    options {
        timestamps()
        timeout(time: 60, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '30'))
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Python 环境') {
            steps {
                bat '''
                    if not exist %VENV%\\Scripts\\python.exe (
                        python -m venv %VENV%
                    )
                    %VENV%\\Scripts\\python.exe -m pip install -r requirements.txt -i https://pypi.org/simple --quiet
                '''
            }
        }

        stage('冒烟收集（导入/marker 校验）') {
            steps {
                bat '%VENV%\\Scripts\\python.exe run.py --suite all --collect-only'
            }
        }

        stage('执行用例') {
            steps {
                bat "%VENV%\\Scripts\\python.exe run.py --suite %SUITE% --alluredir=allure-results -s %PYTEST_ARGS%"
            }
        }

        stage('生成 Allure 报告') {
            steps {
                bat 'allure generate -c -o allure-report allure-results || echo (未安装 allure CLI，跳过本地生成，由 Jenkins 插件发布)'
            }
        }
    }

    post {
        always {
            // Allure 报告发布（需 Jenkins 安装 Allure Plugin 并在全局工具配置 allure 命令行）
            allure includeProperties: false, includeGraphs: true, results: [[path: 'allure-results']]
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
        }
    }
}

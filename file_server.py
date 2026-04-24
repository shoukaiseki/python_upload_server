from flask import Flask, request, jsonify, send_from_directory
import os
from werkzeug.utils import secure_filename
from datetime import datetime

app = Flask(__name__)

# 配置
UPLOAD_FOLDER = 'E:/canDel'  # 上传文件保存目录
MAX_CONTENT_LENGTH = 16*1024 * 1024 * 1024  # 最大文件大小 16GB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 创建上传目录
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)





@app.route('/upload', methods=['POST'])
def upload_file():
    """
    上传文件接口
    支持单文件和多文件上传
    """
    # 检查是否有文件
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'message': '没有选择文件'
        }), 400

    files = request.files.getlist('file')
    
    if not files or files[0].filename == '':
        return jsonify({
            'success': False,
            'message': '没有选择文件'
        }), 400

    uploaded_files = []
    errors = []

    for file in files:
        if file and file.filename != '':
            # 安全处理文件名
            filename = secure_filename(file.filename)
            
            # 添加时间戳避免文件名冲突
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
            filename = timestamp + filename
            
            # 保存文件
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            uploaded_files.append({
                'filename': filename,
                'original_filename': file.filename,
                'size': os.path.getsize(filepath),
                'path': f'/uploads/{filename}'
            })
        else:
            errors.append(f'文件 {file.filename} 为空')

    if uploaded_files:
        response = {
            'success': True,
            'message': f'成功上传 {len(uploaded_files)} 个文件',
            'files': uploaded_files
        }
        if errors:
            response['warnings'] = errors
        return jsonify(response), 200
    else:
        return jsonify({
            'success': False,
            'message': '文件上传失败',
            'errors': errors
        }), 400


@app.route('/uploads/<filename>', methods=['GET'])
def download_file(filename):
    """下载/访问上传的文件"""
    try:
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    except FileNotFoundError:
        return jsonify({
            'success': False,
            'message': '文件不存在'
        }), 404


@app.route('/files', methods=['GET'])
def list_files():
    """列出所有上传的文件"""
    files = []
    for filename in os.listdir(app.config['UPLOAD_FOLDER']):
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.isfile(filepath):
            files.append({
                'filename': filename,
                'size': os.path.getsize(filepath),
                'modified_time': datetime.fromtimestamp(os.path.getmtime(filepath)).strftime('%Y-%m-%d %H:%M:%S'),
                'url': f'/uploads/{filename}'
            })
    
    return jsonify({
        'success': True,
        'count': len(files),
        'files': files
    })


@app.route('/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    """删除指定文件"""
    try:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(filepath):
            os.remove(filepath)
            return jsonify({
                'success': True,
                'message': f'文件 {filename} 已删除'
            })
        else:
            return jsonify({
                'success': False,
                'message': '文件不存在'
            }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'删除文件失败: {str(e)}'
        }), 500


@app.route('/', methods=['GET'])
def index():
    """首页 - 提供简单的上传表单"""
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>文件上传服务器</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
            }
            .upload-area {
                border: 2px dashed #ccc;
                padding: 40px;
                text-align: center;
                margin: 20px 0;
            }
            button {
                background-color: #4CAF50;
                color: white;
                padding: 10px 20px;
                border: none;
                cursor: pointer;
                margin: 10px 5px;
            }
            button:hover {
                background-color: #45a049;
            }
            button:disabled {
                background-color: #cccccc;
                cursor: not-allowed;
            }
            #result {
                margin-top: 20px;
                padding: 10px;
                border: 1px solid #ddd;
            }
            .progress-container {
                margin: 20px 0;
                display: none;
            }
            .progress-bar {
                width: 100%;
                height: 30px;
                background-color: #f0f0f0;
                border-radius: 5px;
                overflow: hidden;
            }
            .progress-fill {
                height: 100%;
                background-color: #4CAF50;
                width: 0%;
                transition: width 0.3s ease;
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-weight: bold;
            }
            .file-info {
                margin: 10px 0;
                padding: 10px;
                background-color: #f9f9f9;
                border-left: 4px solid #4CAF50;
            }
        </style>
    </head>
    <body>
        <h1>文件上传服务器</h1>
        
        <div class="upload-area">
            <h3>选择文件上传(支持所有文件类型)</h3>
            <input type="file" id="fileInput" multiple>
            <br><br>
            <button onclick="uploadFiles()" id="uploadBtn">上传文件</button>
            <button onclick="listFiles()">查看文件列表</button>
        </div>
        
        <div class="progress-container" id="progressContainer">
            <div class="file-info" id="fileInfo"></div>
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill">0%</div>
            </div>
        </div>
        
        <div id="result"></div>
        
        <script>
            function formatFileSize(bytes) {
                if (bytes === 0) return \'0 Bytes\';
                const k = 1024;
                const sizes = [\'Bytes\', \'KB\', \'MB\', \'GB\'];
                const i = Math.floor(Math.log(bytes) / Math.log(k));
                return Math.round(bytes / Math.pow(k, i) * 100) / 100 + \' \' + sizes[i];
            }
            
            async function uploadFiles() {
                const fileInput = document.getElementById(\'fileInput\');
                const files = fileInput.files;
                const uploadBtn = document.getElementById(\'uploadBtn\');
                const progressContainer = document.getElementById(\'progressContainer\');
                const progressFill = document.getElementById(\'progressFill\');
                const fileInfo = document.getElementById(\'fileInfo\');
                
                if (files.length === 0) {
                    document.getElementById(\'result\').innerHTML = \'<p style="color: red;">请先选择文件</p>\';
                    return;
                }
                
                // 禁用上传按钮
                uploadBtn.disabled = true;
                
                // 显示进度条
                progressContainer.style.display = \'block\';
                progressFill.style.width = \'0%\';
                progressFill.textContent = \'0%\';
                
                // 显示文件信息
                let totalSize = 0;
                for (let i = 0; i < files.length; i++) {
                    totalSize += files[i].size;
                }
                fileInfo.innerHTML = `
                    <strong>准备上传:</strong> ${files.length} 个文件, 总大小: ${formatFileSize(totalSize)}
                `;
                
                const formData = new FormData();
                for (let i = 0; i < files.length; i++) {
                    formData.append(\'file\', files[i]);
                }
                
                try {
                    const xhr = new XMLHttpRequest();
                    
                    // 监听上传进度
                    xhr.upload.addEventListener(\'progress\', function(e) {
                        if (e.lengthComputable) {
                            const percentComplete = Math.round((e.loaded / e.total) * 100);
                            progressFill.style.width = percentComplete + \'%\';
                            progressFill.textContent = percentComplete + \'%\';
                            fileInfo.innerHTML = `
                                <strong>上传中...</strong> ${formatFileSize(e.loaded)} / ${formatFileSize(e.total)}
                            `;
                        }
                    });
                    
                    // 监听上传完成
                    xhr.addEventListener(\'load\', function() {
                        if (xhr.status === 200) {
                            const data = JSON.parse(xhr.responseText);
                            progressFill.style.backgroundColor = \'#4CAF50\';
                            fileInfo.innerHTML = \'<strong>上传成功!</strong>\';
                            document.getElementById(\'result\').innerHTML = 
                                \'<pre>\' + JSON.stringify(data, null, 2) + \'</pre>\';
                        } else {
                            progressFill.style.backgroundColor = \'#f44336\';
                            fileInfo.innerHTML = \'<strong>上传失败!</strong>\';
                            document.getElementById(\'result\').innerHTML = 
                                \'<p style="color: red;">上传失败: 状态码 \' + xhr.status + \'</p>\';
                        }
                        uploadBtn.disabled = false;
                    });
                    
                    // 监听错误
                    xhr.addEventListener(\'error\', function() {
                        progressFill.style.backgroundColor = \'#f44336\';
                        fileInfo.innerHTML = \'<strong>上传出错!</strong>\';
                        document.getElementById(\'result\').innerHTML = 
                            \'<p style="color: red;">上传过程中发生错误</p>\';
                        uploadBtn.disabled = false;
                    });
                    
                    // 发送请求
                    xhr.open(\'POST\', \'/upload\');
                    xhr.send(formData);
                    
                } catch (error) {
                    progressFill.style.backgroundColor = \'#f44336\';
                    fileInfo.innerHTML = \'<strong>上传出错!</strong>\';
                    document.getElementById(\'result\').innerHTML = 
                        \'<p style="color: red;">上传失败: \' + error.message + \'</p>\';
                    uploadBtn.disabled = false;
                }
            }
            
            async function listFiles() {
                try {
                    const response = await fetch(\'/files\');
                    const data = await response.json();
                    document.getElementById(\'result\').innerHTML = 
                        \'<pre>\' + JSON.stringify(data, null, 2) + \'</pre>\';
                } catch (error) {
                    document.getElementById(\'result\').innerHTML = 
                        \'<p style="color: red;">获取文件列表失败: \' + error.message + \'</p>\';
                }
            }
        </script>
    </body>
    </html>
    '''
    return html


if __name__ == '__main__':
    portNum=5550
    print("=" * 50)
    print("文件上传服务器启动中...")
    print(f"上传目录: {os.path.abspath(UPLOAD_FOLDER)}")
    print(f"允许的文件类型: 所有类型")
    print(f"最大文件大小: {MAX_CONTENT_LENGTH // (1024*1024*1024)} GB")
    print("=" * 50)
    print(f"访问 http://localhost:{portNum} 开始使用")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=portNum, debug=True)

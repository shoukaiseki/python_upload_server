#!/usr/bin/env python3
from flask import Flask, request, jsonify, send_from_directory, send_file
import os
from datetime import datetime
import mimetypes

app = Flask(__name__)

# 配置 - 可自定义的共享目录路径
# 根据系统类型选择默认共享目录
if os.name == 'posix':
    # Linux/Unix 系统使用 /tmp
    SHARED_FOLDER = '/tmp'
else:
    # Windows 系统默认共享目录（需要分享时改成你想要的路径）
    SHARED_FOLDER = 'E:/canDel'

MAX_CONTENT_LENGTH = 16*1024 * 1024 * 1024  # 最大文件大小 16GB
MAX_CONTENT_LENGTH = 16*1024 * 1024 * 1024  # 最大文件大小 16GB

app.config['SHARED_FOLDER'] = SHARED_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 创建共享目录（如果不存在）
if not os.path.exists(SHARED_FOLDER):
    os.makedirs(SHARED_FOLDER)


# 复合后缀（多点后缀），按长度倒序匹配
COMPOUND_SUFFIXES = (
    '.tar.gz', '.tar.bz2', '.tar.xz', '.tar.zst', '.tar.lz', '.tar.lzma', '.tar.br',
)


def sanitize_filename(original):
    """保留中文等 Unicode 字符，仅去掉路径分隔符和非法字符"""
    name = original.replace('\\', '/').split('/')[-1].strip()
    name = ''.join(c for c in name if c.isprintable() and c not in '/\\:*?"<>|')
    name = name.strip().strip('.')
    return name or 'unnamed'


def split_name(filename):
    """拆分文件名为主名和后缀，支持 .tar.gz 这类复合后缀"""
    lower = filename.lower()
    for suffix in COMPOUND_SUFFIXES:
        if lower.endswith(suffix) and len(filename) > len(suffix):
            return filename[:-len(suffix)], filename[-len(suffix):]
    stem, ext = os.path.splitext(filename)
    if not stem:
        return filename, ''
    return stem, ext


def unique_filename(folder, filename):
    """文件名不存在则原样返回，存在则追加时间信息：主名_时间信息.后缀"""
    if not os.path.exists(os.path.join(folder, filename)):
        return filename
    base, ext = split_name(filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    candidate = f'{base}_{timestamp}{ext}'
    counter = 1
    while os.path.exists(os.path.join(folder, candidate)):
        candidate = f'{base}_{timestamp}_{counter}{ext}'
        counter += 1
    return candidate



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
            filename = sanitize_filename(file.filename)

            # 文件名不存在则直接使用，存在则追加时间信息避免冲突
            filename = unique_filename(app.config['SHARED_FOLDER'], filename)
            
            # 保存文件
            filepath = os.path.join(app.config['SHARED_FOLDER'], filename)
            file.save(filepath)
            
            uploaded_files.append({
                'filename': filename,
                'original_filename': file.filename,
                'size': os.path.getsize(filepath),
                'download_url': f'/download/{filename}'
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


@app.route('/download/<path:filename>', methods=['GET'])
def download_file(filename):
    """
    下载指定文件
    支持子目录中的文件访问，例如: /download/folder/subfolder/file.txt
    """
    try:
        # 安全检查：防止目录遍历攻击
        safe_path = os.path.normpath(os.path.join(app.config['SHARED_FOLDER'], filename))
        if not safe_path.startswith(os.path.normpath(app.config['SHARED_FOLDER'])):
            return jsonify({
                'success': False,
                'message': '非法的文件路径'
            }), 403
        
        if not os.path.exists(safe_path):
            return jsonify({
                'success': False,
                'message': '文件不存在'
            }), 404
        
        if os.path.isdir(safe_path):
            return jsonify({
                'success': False,
                'message': '这是一个目录，不是文件'
            }), 400
        
        # 获取文件名用于下载
        download_name = os.path.basename(safe_path)
        
        # 发送文件，支持断点续传和大文件下载
        return send_from_directory(
            os.path.dirname(safe_path),
            download_name,
            as_attachment=True
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'下载文件失败: {str(e)}'
        }), 500


@app.route('/browse/<path:subpath>', methods=['GET'])
def browse_directory(subpath):
    """
    浏览目录内容（可选功能）
    可以查看目录下的文件和子目录列表
    """
    try:
        # 安全检查：防止目录遍历攻击
        safe_path = os.path.normpath(os.path.join(app.config['SHARED_FOLDER'], subpath))
        if not safe_path.startswith(os.path.normpath(app.config['SHARED_FOLDER'])):
            return jsonify({
                'success': False,
                'message': '非法的路径'
            }), 403
        
        if not os.path.exists(safe_path):
            return jsonify({
                'success': False,
                'message': '路径不存在'
            }), 404
        
        if os.path.isfile(safe_path):
            return jsonify({
                'success': False,
                'message': '这是一个文件，不是目录'
            }), 400
        
        # 列出目录内容
        items = []
        for item in os.listdir(safe_path):
            item_path = os.path.join(safe_path, item)
            is_dir = os.path.isdir(item_path)
            item_info = {
                'name': item,
                'type': 'directory' if is_dir else 'file',
                'size': os.path.getsize(item_path) if not is_dir else 0,
                'modified_time': datetime.fromtimestamp(os.path.getmtime(item_path)).strftime('%Y-%m-%d %H:%M:%S'),
            }
            if not is_dir:
                item_info['download_url'] = f'/download/{os.path.join(subpath, item).replace(chr(92), chr(47))}'
            else:
                item_info['browse_url'] = f'/browse/{os.path.join(subpath, item).replace(chr(92), chr(47))}'
            items.append(item_info)
        
        return jsonify({
            'success': True,
            'path': subpath,
            'count': len(items),
            'items': sorted(items, key=lambda x: (x['type'] != 'directory', x['name'].lower()))
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'浏览目录失败: {str(e)}'
        }), 500


@app.route('/files', methods=['GET'])
def list_files():
    """
    列出共享目录（及子目录）下的所有文件和目录
    支持 path 参数浏览子目录，例如: /files?path=subfolder1/subfolder2
    """
    try:
        subpath = request.args.get('path', '')
        
        # 安全检查：防止目录遍历攻击
        if subpath:
            target_path = os.path.normpath(os.path.join(app.config['SHARED_FOLDER'], subpath))
            if not target_path.startswith(os.path.normpath(app.config['SHARED_FOLDER'])):
                return jsonify({
                    'success': False,
                    'message': '非法的路径'
                }), 403
        else:
            target_path = app.config['SHARED_FOLDER']
        
        if not os.path.exists(target_path):
            return jsonify({
                'success': False,
                'message': '路径不存在'
            }), 404
        
        if os.path.isfile(target_path):
            return jsonify({
                'success': False,
                'message': '这是一个文件，不是目录'
            }), 400
        
        files = []
        dirs = []
        for name in os.listdir(target_path):
            item_path = os.path.join(target_path, name)
            is_dir = os.path.isdir(item_path)
            relative_path = os.path.join(subpath, name).replace(chr(92), chr(47)) if subpath else name
            
            if is_dir:
                dirs.append({
                    'name': name,
                    'type': 'directory',
                    'modified_time': datetime.fromtimestamp(os.path.getmtime(item_path)).strftime('%Y-%m-%d %H:%M:%S'),
                    'browse_url': f'/files?path={relative_path}'
                })
            else:
                files.append({
                    'filename': name,
                    'path': relative_path,
                    'size': os.path.getsize(item_path),
                    'modified_time': datetime.fromtimestamp(os.path.getmtime(item_path)).strftime('%Y-%m-%d %H:%M:%S'),
                    'download_url': f'/download/{relative_path}'
                })
        
        return jsonify({
            'success': True,
            'count': len(files),
            'dir_count': len(dirs),
            'shared_folder': app.config['SHARED_FOLDER'],
            'current_path': subpath,
            'parent_path': os.path.dirname(subpath).replace(chr(92), chr(47)) if subpath else None,
            'directories': sorted(dirs, key=lambda x: x['name'].lower()),
            'files': sorted(files, key=lambda x: x['filename'].lower())
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取文件列表失败: {str(e)}'
        }), 500





@app.route('/', methods=['GET'])
def index():
    """首页 - 提供文件上传、浏览和下载界面"""
    html = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>文件服务器 - 上传&下载</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 1200px;
                margin: 30px auto;
                padding: 20px;
                background-color: #f5f5f5;
            }
            h1 {
                color: #333;
                border-bottom: 3px solid #4CAF50;
                padding-bottom: 10px;
            }
            .info-box {
                background-color: #e3f2fd;
                border-left: 4px solid #2196F3;
                padding: 15px;
                margin: 20px 0;
            }
            .section {
                background-color: white;
                padding: 20px;
                border-radius: 5px;
                box-shadow: 0 2px 5px rgba(0,0,0,0.1);
                margin: 20px 0;
            }
            .upload-area {
                border: 2px dashed #ccc;
                padding: 30px;
                text-align: center;
                margin: 15px 0;
                background-color: #fafafa;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 15px;
            }
            th, td {
                padding: 12px;
                text-align: left;
                border-bottom: 1px solid #ddd;
            }
            th {
                background-color: #4CAF50;
                color: white;
            }
            tr:hover {
                background-color: #f5f5f5;
            }
            button, .btn {
                background-color: #4CAF50;
                color: white;
                padding: 6px 14px;
                border: none;
                cursor: pointer;
                text-decoration: none;
                display: inline-block;
                border-radius: 4px;
                margin: 2px;
                white-space: nowrap;
                line-height: 1.4;
            }
            button:hover, .btn:hover {
                background-color: #45a049;
            }
            button:disabled {
                background-color: #cccccc;
                cursor: not-allowed;
            }
            .btn-blue {
                background-color: #2196F3;
            }
            .btn-blue:hover {
                background-color: #0b7dda;
            }
            .btn-red {
                background-color: #f44336;
            }
            .btn-red:hover {
                background-color: #da190b;
            }
            #result {
                margin-top: 20px;
                padding: 15px;
                background-color: white;
                border-radius: 5px;
                box-shadow: 0 2px 5px rgba(0,0,0,0.1);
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
            .folder-icon {
                color: #FFC107;
                margin-right: 5px;
            }
            .file-icon {
                color: #2196F3;
                margin-right: 5px;
            }
            input[type="file"] {
                margin: 10px 0;
            }
            .breadcrumb {
                padding: 10px 0;
                margin: 10px 0;
                font-size: 14px;
                color: #555;
                border-bottom: 1px solid #eee;
            }
            .breadcrumb a {
                color: #2196F3;
                text-decoration: none;
            }
            .breadcrumb a:hover {
                text-decoration: underline;
            }
            .breadcrumb-sep {
                color: #999;
                margin: 0 5px;
            }
            .breadcrumb-current {
                color: #333;
                font-weight: bold;
            }
        </style>
    </head>
    <body>
        <h1>📁 文件服务器 - 上传&下载</h1>
        
        <div class="info-box">
            <strong>共享目录:</strong> <span id="sharedFolder">加载中...</span><br>
            <strong>说明:</strong> 支持文件上传、浏览和下载，支持所有文件类型。
        </div>
        
        <!-- 上传区域 -->
        <div class="section">
            <h3>📤 上传文件</h3>
            <div class="upload-area">
                <input type="file" id="fileInput" multiple>
                <br><br>
                <button onclick="uploadFiles()" id="uploadBtn">⬆️ 上传文件</button>
            </div>
            
            <div class="progress-container" id="progressContainer">
                <div class="file-info" id="fileInfo"></div>
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill">0%</div>
                </div>
            </div>
        </div>
        
        <!-- 文件列表区域 -->
        <div class="section">
            <h3>📂 文件列表</h3>
            <button onclick="loadFiles()" class="btn-blue">🔄 刷新文件列表</button>
            <div id="breadcrumb"></div>
            <div id="fileListContainer">
                <p>正在加载文件列表...</p>
            </div>
        </div>
        
        <div id="result"></div>
        
        <script>
            let currentPath = \'\';
            
            function formatFileSize(bytes) {
                if (bytes === 0) return \'0 Bytes\';
                const k = 1024;
                const sizes = [\'Bytes\', \'KB\', \'MB\', \'GB\', \'TB\'];
                const i = Math.floor(Math.log(bytes) / Math.log(k));
                return Math.round(bytes / Math.pow(k, i) * 100) / 100 + \' \' + sizes[i];
            }
            
            function renderBreadcrumb(currentPath) {
                const parts = currentPath ? currentPath.split(\'/\') : [];
                let html = `<div class="breadcrumb"><a href="#" onclick="navigateTo(\'\'); return false;">📁 根目录</a>`;
                let accumulated = \'\';
                for (let i = 0; i < parts.length; i++) {
                    accumulated = accumulated ? accumulated + \'/\' + parts[i] : parts[i];
                    if (i === parts.length - 1) {
                        html += ` <span class="breadcrumb-sep">&#8250;</span> <span class="breadcrumb-current">${parts[i]}</span>`;
                    } else {
                        html += ` <span class="breadcrumb-sep">&#8250;</span> <a href="#" onclick="navigateTo(\'${accumulated}\'); return false;">${parts[i]}</a>`;
                    }
                }
                html += \'</div>\';
                return html;
            }
            
            function navigateTo(path) {
                currentPath = path;
                loadFiles();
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
                
                uploadBtn.disabled = true;
                progressContainer.style.display = \'block\';
                progressFill.style.width = \'0%\';
                progressFill.textContent = \'0%\';
                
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
                    
                    xhr.addEventListener(\'load\', function() {
                        if (xhr.status === 200) {
                            const data = JSON.parse(xhr.responseText);
                            progressFill.style.backgroundColor = \'#4CAF50\';
                            fileInfo.innerHTML = \'<strong>✅ 上传成功!</strong>\';
                            document.getElementById(\'result\').innerHTML = 
                                \'<pre>\' + JSON.stringify(data, null, 2) + \'</pre>\';
                            loadFiles();
                            document.getElementById(\'fileInput\').value = \'\';
                        } else {
                            progressFill.style.backgroundColor = \'#f44336\';
                            fileInfo.innerHTML = \'<strong>❌ 上传失败!</strong>\';
                            document.getElementById(\'result\').innerHTML = 
                                \'<p style="color: red;">上传失败: 状态码 \' + xhr.status + \'</p>\';
                        }
                        uploadBtn.disabled = false;
                    });
                    
                    xhr.addEventListener(\'error\', function() {
                        progressFill.style.backgroundColor = \'#f44336\';
                        fileInfo.innerHTML = \'<strong>❌ 上传出错!</strong>\';
                        document.getElementById(\'result\').innerHTML = 
                            \'<p style="color: red;">上传过程中发生错误</p>\';
                        uploadBtn.disabled = false;
                    });
                    
                    xhr.open(\'POST\', \'/upload\');
                    xhr.send(formData);
                    
                } catch (error) {
                    progressFill.style.backgroundColor = \'#f44336\';
                    fileInfo.innerHTML = \'<strong>❌ 上传出错!</strong>\';
                    document.getElementById(\'result\').innerHTML = 
                        \'<p style="color: red;">上传失败: \' + error.message + \'</p>\';
                    uploadBtn.disabled = false;
                }
            }
            
            async function loadFiles() {
                try {
                    const url = currentPath ? \'/files?path=\' + encodeURIComponent(currentPath) : \'/files\';
                    const response = await fetch(url);
                    const data = await response.json();
                    
                    document.getElementById(\'sharedFolder\').textContent = data.shared_folder || \'未知\';
                    document.getElementById(\'breadcrumb\').innerHTML = renderBreadcrumb(data.current_path);
                    
                    if (!data.success) {
                        document.getElementById(\'fileListContainer\').innerHTML = \'<p style="color: red;">\' + data.message + \'</p>\';
                        return;
                    }
                    
                    let html = \'<table><thead><tr><th>类型</th><th>名称</th><th>大小</th><th>修改时间</th><th>操作</th></tr></thead><tbody>\';
                    
                    if (data.parent_path !== null) {
                        html += `
                            <tr style="background-color: #f0f0f0; cursor: pointer;">
                                <td><span class="folder-icon">📂</span></td>
                                <td><a href="#" onclick="navigateTo(\'${data.parent_path}\'); return false;" style="text-decoration: none; color: #333; font-weight: bold;">.. (返回上级)</a></td>
                                <td></td>
                                <td></td>
                                <td></td>
                            </tr>
                        `;
                    }
                    
                    if (data.directories && data.directories.length > 0) {
                        data.directories.forEach(dir => {
                            html += `
                                <tr style="cursor: pointer;">
                                    <td><span class="folder-icon">📁</span></td>
                                    <td><a href="#" onclick="navigateTo(\'${dir.browse_url.replace(\'/files?path=\', \'\')}\'); return false;" style="text-decoration: none; color: #333; font-weight: bold;">${dir.name}</a></td>
                                    <td>-</td>
                                    <td>${dir.modified_time}</td>
                                    <td></td>
                                </tr>
                            `;
                        });
                    }
                    
                    if (data.files && data.files.length > 0) {
                        data.files.forEach(file => {
                            html += `
                                <tr>
                                    <td><span class="file-icon">📄</span></td>
                                    <td>${file.filename}</td>
                                    <td>${formatFileSize(file.size)}</td>
                                    <td>${file.modified_time}</td>
                                    <td style="white-space: nowrap;">
                                        <a href="${file.download_url}" class="btn" download>⬇️ 下载</a>
                                    </td>
                                </tr>
                            `;
                        });
                    }
                    
                    html += \'</tbody></table>\';
                    
                    if ((!data.files || data.files.length === 0) && (!data.directories || data.directories.length === 0)) {
                        html = \'<p style="color: #999; text-align: center; padding: 40px;">当前目录下没有文件或子目录</p>\';
                    }
                    
                    document.getElementById(\'fileListContainer\').innerHTML = html;
                } catch (error) {
                    document.getElementById(\'fileListContainer\').innerHTML = \'<p style="color: red;">加载文件列表失败: \' + error.message + \'</p>\';
                }
            }
            
            window.onload = loadFiles;
        </script>
    </body>
    </html>
    '''
    return html


if __name__ == '__main__':
    portNum = 5550
    print("=" * 60)
    print("📁 文件服务器启动中... (支持上传&下载)")
    print(f"📂 共享目录: {os.path.abspath(SHARED_FOLDER)}")
    print(f"🌐 访问地址: http://localhost:{portNum}")
    print("=" * 60)
    print("\n使用说明:")
    print("  • 浏览器访问: http://localhost:{portNum}")
    print("  • 上传文件:   POST http://localhost:{portNum}/upload")
    print("  • 下载文件:   GET  http://localhost:{portNum}/download/<文件名>")
    print("  • 浏览目录:   GET  http://localhost:{portNum}/browse/<目录路径>")
    print("  • 文件列表:   GET  http://localhost:{portNum}/files")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=portNum, debug=True)

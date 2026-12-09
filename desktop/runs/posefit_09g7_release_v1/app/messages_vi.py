"""Actionable public text; technical errors and tracebacks remain in local logs."""
def public_error(detail):
    text=str(detail);lower=text.lower()
    if 'model_bundle_invalid' in lower or any(code in text for code in ['MANIFEST_','ARTIFACT_','HASH_MISMATCH','MODEL_LOAD_ERROR','SEMANTIC_LABEL','FEATURE_MISMATCH','DIMENSION_MISMATCH','RELEASE_BINDING']):
        return 'Mô hình hoặc cấu hình phát hành không hợp lệ. Camera chưa được mở. Chạy lệnh preflight, kiểm tra đủ tệp của bản phát hành hoặc quay về bản trước; không chọn mô hình khác để thay thế.'
    if 'dependency' in lower or 'library' in lower or 'module' in lower:
        return 'Thư viện không tương thích hoặc bị thiếu. Dùng Python trong .venv đã được phê duyệt và chạy preflight; kiểm tra thư mục deps của bản phát hành.'
    if 'already in use' in lower or 'busy' in lower:
        return 'Camera đang được ứng dụng khác sử dụng. Đóng ứng dụng đó, chờ camera được giải phóng rồi nhấn Start Camera lại.'
    if any(s in lower for s in ['cannot open','camera','capture','disconnected']):
        return 'Không mở hoặc nhận được hình từ camera đã chọn. Kiểm tra quyền camera, kết nối, backend và index; đóng ứng dụng khác đang dùng camera rồi nhấn Start Camera. Không tự chuyển sang camera khác.'
    if any(s in lower for s in ['worker','inference','processing','timed out']):
        return 'Tiến trình xử lý bị dừng hoặc quá thời gian chờ. Chờ trạng thái đã dừng, kiểm tra log kỹ thuật rồi nhấn Start Camera để tạo phiên mới.'
    return 'Cấu hình hoặc thao tác không hợp lệ. Kiểm tra backend, index 0–63 và cấu hình đã được phê duyệt; dừng phiên trước khi thử lại.'


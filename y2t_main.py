import re
from urllib.parse import urlparse, parse_qs
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter
import json

def extract_video_id(url):
    """
    YouTubeのURLからビデオIDを抽出する
    """
    # YouTubeのURLパターンをチェック
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([^&\n?#]+)',
        r'youtube\.com\/watch\?.*v=([^&\n?#]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None

def get_subtitles(video_id, languages=None):
    """
    指定されたビデオIDの字幕を取得する
    
    Args:
        video_id (str): YouTubeのビデオID
        languages (list): 取得したい言語のリスト（例: ['ja', 'en']）
    
    Returns:
        dict: 字幕データ
    """
    try:
        if languages:
            # 指定された言語で字幕を取得
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            
            # 利用可能な言語を確認
            available_languages = [transcript.language_code for transcript in transcript_list]
            print(f"利用可能な言語: {available_languages}")
            
            # 指定された言語で字幕を取得
            for lang in languages:
                try:
                    transcript = transcript_list.find_transcript([lang])
                    subtitles = transcript.fetch()
                    return {
                        'video_id': video_id,
                        'language': lang,
                        'subtitles': subtitles,
                        'formatted_text': format_subtitles(subtitles)
                    }
                except Exception as e:
                    print(f"言語 {lang} での字幕取得に失敗: {e}")
                    continue
            
            # 指定された言語が見つからない場合、自動生成字幕を試す
            print("指定された言語が見つかりません。自動生成字幕を試します...")
            try:
                transcript = transcript_list.find_generated_transcript(languages)
                subtitles = transcript.fetch()
                return {
                    'video_id': video_id,
                    'language': languages[0],
                    'subtitles': subtitles,
                    'formatted_text': format_subtitles(subtitles),
                    'is_auto_generated': True
                }
            except Exception as e:
                print(f"自動生成字幕の取得にも失敗: {e}")
                return None
        else:
            # デフォルトで日本語字幕を取得
            subtitles = YouTubeTranscriptApi.get_transcript(video_id, languages=['ja'])
            return {
                'video_id': video_id,
                'language': 'ja',
                'subtitles': subtitles,
                'formatted_text': format_subtitles(subtitles)
            }
    
    except Exception as e:
        print(f"字幕の取得に失敗しました: {e}")
        return None

def format_subtitles(subtitles):
    """
    字幕データをテキスト形式にフォーマットする
    """
    formatter = TextFormatter()
    return formatter.format_transcript(subtitles)

def save_subtitles_to_file(subtitles_data, filename=None):
    """
    字幕データをファイルに保存する
    """
    if not filename:
        filename = f"subtitles_{subtitles_data['video_id']}.txt"
    
    # テキストファイルとして保存
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(subtitles_data['formatted_text'])
    
    # JSONファイルとしても保存（詳細データ）
    json_filename = filename.replace('.txt', '.json')
    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(subtitles_data, f, ensure_ascii=False, indent=2)
    
    print(f"字幕データを保存しました:")
    print(f"  テキストファイル: {filename}")
    print(f"  JSONファイル: {json_filename}")

def main():
    """
    メイン関数
    """
    print("YouTube字幕取得ツール")
    print("=" * 50)
    
    # YouTubeのURLを入力
    url = input("YouTubeのURLを入力してください: ").strip()
    
    if not url:
        print("URLが入力されていません。")
        return
    
    # ビデオIDを抽出
    video_id = extract_video_id(url)
    if not video_id:
        print("有効なYouTubeのURLではありません。")
        return
    
    print(f"ビデオID: {video_id}")
    
    # 言語を選択
    print("\n言語を選択してください:")
    print("1. 日本語 (ja)")
    print("2. 英語 (en)")
    print("3. 自動検出")
    print("4. カスタム言語")
    
    choice = input("選択してください (1-4): ").strip()
    
    languages = None
    if choice == '1':
        languages = ['ja']
    elif choice == '2':
        languages = ['en']
    elif choice == '3':
        languages = None  # 自動検出
    elif choice == '4':
        custom_lang = input("言語コードを入力してください (例: ja, en, fr): ").strip()
        languages = [lang.strip() for lang in custom_lang.split(',')]
    else:
        print("無効な選択です。デフォルトで日本語を使用します。")
        languages = ['ja']
    
    # 字幕を取得
    print("\n字幕を取得中...")
    subtitles_data = get_subtitles(video_id, languages)
    
    if subtitles_data:
        print("\n字幕の取得が完了しました！")
        print(f"言語: {subtitles_data['language']}")
        if subtitles_data.get('is_auto_generated'):
            print("※ 自動生成字幕です")
        
        # 字幕の一部を表示
        print("\n字幕のプレビュー:")
        print("-" * 50)
        lines = subtitles_data['formatted_text'].split('\n')
        for i, line in enumerate(lines[:10]):  # 最初の10行を表示
            if line.strip():
                print(line)
        if len(lines) > 10:
            print("...")
        
        # ファイルに保存するか確認
        save_choice = input("\n字幕データをファイルに保存しますか？ (y/n): ").strip().lower()
        if save_choice in ['y', 'yes', 'はい']:
            filename = input("ファイル名を入力してください (空の場合は自動生成): ").strip()
            if not filename:
                filename = None
            save_subtitles_to_file(subtitles_data, filename)
    else:
        print("字幕の取得に失敗しました。")
        print("考えられる原因:")
        print("- 動画に字幕が設定されていない")
        print("- 指定された言語の字幕が利用できない")
        print("- 動画が非公開または削除されている")

if __name__ == "__main__":
    main()

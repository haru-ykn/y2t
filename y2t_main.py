import re
import os
import tempfile
from urllib.parse import urlparse, parse_qs
from youtube_transcript_api import YouTubeTranscriptApi
import json
import yt_dlp
import speech_recognition as sr
from pydub import AudioSegment
import ffmpeg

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
        api = YouTubeTranscriptApi()
        
        if languages:
            # 指定された言語で字幕を取得
            for lang in languages:
                try:
                    subtitles = api.fetch(video_id, languages=[lang])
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
                # 利用可能な言語を確認
                transcript_list = api.list(video_id)
                available_languages = []
                for transcript in transcript_list:
                    available_languages.append(transcript.language_code)
                print(f"利用可能な言語: {available_languages}")
                
                # 最初の利用可能な言語で字幕を取得
                if available_languages:
                    first_lang = available_languages[0]
                    subtitles = api.fetch(video_id, languages=[first_lang])
                    return {
                        'video_id': video_id,
                        'language': first_lang,
                        'subtitles': subtitles,
                        'formatted_text': format_subtitles(subtitles),
                        'is_auto_generated': True
                    }
            except Exception as e:
                print(f"自動生成字幕の取得にも失敗: {e}")
                return None
        else:
            # デフォルトで英語字幕を取得（日本語がない場合が多いため）
            try:
                subtitles = api.fetch(video_id, languages=['ja'])
                return {
                    'video_id': video_id,
                    'language': 'ja',
                    'subtitles': subtitles,
                    'formatted_text': format_subtitles(subtitles)
                }
            except:
                # 日本語がない場合は英語を試す
                subtitles = api.fetch(video_id, languages=['en'])
                return {
                    'video_id': video_id,
                    'language': 'en',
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
    formatted_text = ""
    for subtitle in subtitles:
        # Handle both dictionary format and FetchedTranscriptSnippet objects
        if hasattr(subtitle, 'text'):
            # FetchedTranscriptSnippet object
            formatted_text += subtitle.text + "\n"
        elif isinstance(subtitle, dict) and 'text' in subtitle:
            # Dictionary format
            formatted_text += subtitle['text'] + "\n"
        else:
            # Try to convert to string
            formatted_text += str(subtitle) + "\n"
    return formatted_text.strip()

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

def download_audio(video_id, output_path=None):
    """
    YouTubeの動画から音声をダウンロードする
    
    Args:
        video_id (str): YouTubeのビデオID
        output_path (str): 出力ファイルパス
    
    Returns:
        str: ダウンロードした音声ファイルのパス
    """
    if not output_path:
        output_path = f"audio_{video_id}.wav"
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'wav',
        }],
        'outtmpl': output_path.replace('.wav', ''),
        'quiet': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            url = f"https://www.youtube.com/watch?v={video_id}"
            ydl.download([url])
        
        # ファイル名を確認（拡張子が付いている場合）
        if os.path.exists(output_path):
            return output_path
        else:
            # 拡張子なしのファイル名を試す
            base_path = output_path.replace('.wav', '')
            if os.path.exists(f"{base_path}.wav"):
                return f"{base_path}.wav"
            else:
                raise FileNotFoundError("音声ファイルが見つかりません")
    
    except Exception as e:
        print(f"音声のダウンロードに失敗しました: {e}")
        return None

def transcribe_audio(audio_file_path, language='ja-JP'):
    """
    音声ファイルから文字起こしを行う
    
    Args:
        audio_file_path (str): 音声ファイルのパス
        language (str): 音声認識の言語コード
    
    Returns:
        str: 文字起こし結果のテキスト
    """
    recognizer = sr.Recognizer()
    
    try:
        # 音声ファイルを読み込み
        with sr.AudioFile(audio_file_path) as source:
            print("音声を読み込み中...")
            audio = recognizer.record(source)
        
        print("音声認識を実行中...")
        # Google Speech Recognitionを使用して文字起こし
        text = recognizer.recognize_google(audio, language=language)
        return text
    
    except sr.UnknownValueError:
        print("音声を認識できませんでした")
        return None
    except sr.RequestError as e:
        print(f"音声認識サービスでエラーが発生しました: {e}")
        return None
    except Exception as e:
        print(f"音声認識中にエラーが発生しました: {e}")
        return None

def split_audio_for_transcription(audio_file_path, segment_length=30000):
    """
    長い音声ファイルを短いセグメントに分割する
    
    Args:
        audio_file_path (str): 音声ファイルのパス
        segment_length (int): セグメントの長さ（ミリ秒）
    
    Returns:
        list: 分割された音声ファイルのパスのリスト
    """
    try:
        audio = AudioSegment.from_wav(audio_file_path)
        segments = []
        
        # 音声をセグメントに分割
        for i in range(0, len(audio), segment_length):
            segment = audio[i:i + segment_length]
            segment_path = f"temp_segment_{i//segment_length}.wav"
            segment.export(segment_path, format="wav")
            segments.append(segment_path)
        
        return segments
    
    except Exception as e:
        print(f"音声の分割に失敗しました: {e}")
        return None

def transcribe_long_audio(audio_file_path, language='ja-JP'):
    """
    長い音声ファイルを分割して文字起こしを行う
    
    Args:
        audio_file_path (str): 音声ファイルのパス
        language (str): 音声認識の言語コード
    
    Returns:
        str: 文字起こし結果のテキスト
    """
    print("長い音声ファイルを処理中...")
    
    # 音声ファイルを分割
    segments = split_audio_for_transcription(audio_file_path)
    if not segments:
        return None
    
    full_transcript = ""
    
    for i, segment_path in enumerate(segments):
        print(f"セグメント {i+1}/{len(segments)} を処理中...")
        
        # セグメントを文字起こし
        segment_text = transcribe_audio(segment_path, language)
        
        if segment_text:
            full_transcript += segment_text + "\n"
        
        # 一時ファイルを削除
        try:
            os.remove(segment_path)
        except:
            pass
    
    return full_transcript.strip()

def main():
    """
    メイン関数
    """
    print("YouTube字幕・音声文字起こしツール")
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
    
    # 処理方法を選択
    print("\n処理方法を選択してください:")
    print("1. 既存の字幕を取得")
    print("2. 音声から文字起こし")
    print("3. 両方を試す（字幕がない場合のみ音声認識）")
    
    method_choice = input("選択してください (1-3): ").strip()
    
    if method_choice == '1':
        process_subtitles_only(video_id)
    elif method_choice == '2':
        process_audio_transcription(video_id)
    elif method_choice == '3':
        process_both_methods(video_id)
    else:
        print("無効な選択です。デフォルトで字幕取得を実行します。")
        process_subtitles_only(video_id)

def process_subtitles_only(video_id):
    """
    字幕のみを処理する
    """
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

def process_audio_transcription(video_id):
    """
    音声から文字起こしを処理する
    """
    print("\n音声から文字起こしを開始します...")
    
    # 言語を選択
    print("\n音声認識の言語を選択してください:")
    print("1. 日本語 (ja-JP)")
    print("2. 英語 (en-US)")
    print("3. カスタム言語")
    
    choice = input("選択してください (1-3): ").strip()
    
    language = 'ja-JP'  # デフォルト
    if choice == '1':
        language = 'ja-JP'
    elif choice == '2':
        language = 'en-US'
    elif choice == '3':
        custom_lang = input("言語コードを入力してください (例: ja-JP, en-US, fr-FR): ").strip()
        language = custom_lang
    else:
        print("無効な選択です。デフォルトで日本語を使用します。")
    
    # 音声をダウンロード
    print("\n音声をダウンロード中...")
    audio_file = download_audio(video_id)
    
    if not audio_file:
        print("音声のダウンロードに失敗しました。")
        return
    
    print(f"音声ファイル: {audio_file}")
    
    # 音声から文字起こし
    print("\n音声認識を実行中...")
    transcript = transcribe_long_audio(audio_file, language)
    
    if transcript:
        print("\n文字起こしが完了しました！")
        print("\n文字起こし結果:")
        print("-" * 50)
        print(transcript)
        
        # ファイルに保存するか確認
        save_choice = input("\n文字起こし結果をファイルに保存しますか？ (y/n): ").strip().lower()
        if save_choice in ['y', 'yes', 'はい']:
            filename = input("ファイル名を入力してください (空の場合は自動生成): ").strip()
            if not filename:
                filename = f"transcript_{video_id}.txt"
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(transcript)
            print(f"文字起こし結果を保存しました: {filename}")
    else:
        print("文字起こしに失敗しました。")
    
    '''
    # 一時ファイルを削除
    try:
        os.remove(audio_file)
        print(f"一時ファイルを削除しました: {audio_file}")
    except:
        pass
    '''

def process_both_methods(video_id):
    """
    字幕と音声認識の両方を試す
    """
    print("\n字幕取得を試行中...")
    subtitles_data = get_subtitles(video_id, ['ja', 'en'])
    
    if subtitles_data:
        print("\n字幕の取得が完了しました！")
        print(f"言語: {subtitles_data['language']}")
        if subtitles_data.get('is_auto_generated'):
            print("※ 自動生成字幕です")
        
        # 字幕の一部を表示
        print("\n字幕のプレビュー:")
        print("-" * 50)
        lines = subtitles_data['formatted_text'].split('\n')
        for i, line in enumerate(lines[:10]):
            if line.strip():
                print(line)
        if len(lines) > 10:
            print("...")
        
        # ファイルに保存
        save_subtitles_to_file(subtitles_data)
    else:
        print("字幕の取得に失敗しました。音声認識を試行します...")
        process_audio_transcription(video_id)

if __name__ == "__main__":
    main()

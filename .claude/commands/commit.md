---
name: commit
description: 현재 변경사항을 분석하고 커밋한 후 push
---

현재 변경사항을 분석하고 의미있는 커밋 메시지를 작성한 후:

1. `git status`로 현재 변경사항 확인
2. `git diff`로 변경 내용 분석
3. `git add .` 또는 선택적으로 파일 스테이징
4. 변경사항에 맞는 적절한 커밋 메시지 작성
   - feat: 새로운 기능 추가
   - fix: 버그 수정
   - docs: 문서 수정
   - style: 코드 포맷팅, 세미콜론 누락 등
   - refactor: 코드 리팩토링
   - test: 테스트 추가 또는 수정
   - chore: 빌드 업무 수정, 패키지 매니저 수정 등
5. `git commit -m "커밋 메시지"`로 커밋
6. `git push` 또는 `git push origin <branch>`로 원격 저장소에 push
7. 커밋 완료 메시지 출력
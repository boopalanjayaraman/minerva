
        
export interface UserProfile {
  name: string;
  email: string;
  avatarUrl: string;
  role: string;
}

export const CURRENT_USER: UserProfile = {
  name: "Dr. Sarah Smith",
  email: "dr_smith@hospital.org",
  avatarUrl: "https://api.dicebear.com/7.x/avataaars/svg?seed=Sarah",
  role: "Frontline Clinician"
};

export const LOGIN_BACKGROUND_IMAGE = "https://spark-builder.s3.us-east-1.amazonaws.com/image/2026/3/11/eeb930e0-aa74-40c2-868a-99a07af117cc.png";
        
      